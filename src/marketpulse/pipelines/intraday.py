"""Intraday 1-minute volatility pipeline independent from orchestration runtime."""

from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from hashlib import sha256

from marketpulse.backtesting.walk_forward import WalkForwardConfig, run_walk_forward
from marketpulse.baselines.naive import BaselineKind
from marketpulse.contracts.datasets import DatasetManifest, ForecastEvaluationRow
from marketpulse.contracts.forecasts import ForecastTarget
from marketpulse.contracts.instruments import InstrumentId
from marketpulse.contracts.market import Candle, CandleInterval
from marketpulse.datasets.builder import build_training_dataset
from marketpulse.features.market_v2 import build_market_v2_features
from marketpulse.ingestion.binance_usdm import BinanceUsdMClient
from marketpulse.metrics.forecast import evaluate_forecasts
from marketpulse.observability.market_data import MarketDataMetrics
from marketpulse.pipelines.c1 import BackfillResult, BaselineExperiment
from marketpulse.quality.candles import validate_candles
from marketpulse.reporting.baseline import (
    BaselineResult,
    render_baseline_report,
    render_forecast_svg,
)
from marketpulse.storage.parquet_lake import RawCandleLake
from marketpulse.targets.realized_volatility import build_intraday_realized_targets

_TARGET = ForecastTarget.LOG_REALIZED_VARIANCE_15M


def default_intraday_walk_forward() -> WalkForwardConfig:
    """Return minute-based defaults sized for a 1-minute dataset."""
    return WalkForwardConfig(
        minimum_train_rows=24 * 60 * 7,
        test_rows=24 * 60,
        step_rows=24 * 60,
        purge_rows=15,
        rolling_window=24 * 60,
    )


class IntradayPipeline:
    """Coordinate 1-minute ingestion, immutable storage, and 15m baselines."""

    def __init__(
        self,
        client: BinanceUsdMClient,
        lake: RawCandleLake,
        metrics: MarketDataMetrics | None = None,
    ) -> None:
        """Inject network and storage boundaries for deterministic tests."""
        self._client = client
        self._lake = lake
        self._metrics = metrics or MarketDataMetrics()

    @property
    def metrics(self) -> MarketDataMetrics:
        """Expose the isolated Prometheus registry for serving or persistence."""
        return self._metrics

    def backfill(
        self, instrument: InstrumentId, *, start: datetime, end: datetime
    ) -> BackfillResult:
        """Validate the live contract, fetch 1m candles, gate quality, and persist."""
        contract = self._client.get_contract(instrument)
        candles = self._client.fetch_closed_candles(
            instrument,
            interval=CandleInterval.ONE_MINUTE,
            start=start,
            end=end,
        )
        report = validate_candles(
            candles,
            expected_start=start,
            expected_end=end,
            checked_at=max(end, datetime.now(UTC)),
            interval=CandleInterval.ONE_MINUTE,
        )
        self._metrics.observe(report, source="binance-usdm")
        manifests = self._lake.persist(
            candles,
            exchange_contract_type=contract.contract_type,
        )
        return BackfillResult(candles=candles, quality=report, manifests=manifests)

    def run_baselines(
        self,
        candles: Sequence[Candle],
        *,
        cutoff: datetime,
        walk_forward: WalkForwardConfig | None = None,
    ) -> BaselineExperiment:
        """Build point-in-time intraday datasets and compare 15m volatility baselines."""
        grouped: dict[str, list[Candle]] = defaultdict(list)
        for candle in candles:
            grouped[candle.instrument.canonical].append(candle)
        config = walk_forward or default_intraday_walk_forward()
        manifests: list[DatasetManifest] = []
        evaluations: list[ForecastEvaluationRow] = []
        results: list[BaselineResult] = []
        charts: list[tuple[str, str]] = []
        for instrument_candles in grouped.values():
            ordered = tuple(sorted(instrument_candles, key=lambda item: item.open_time))
            features = build_market_v2_features(ordered)
            targets = build_intraday_realized_targets(ordered)
            dataset = build_training_dataset(
                features,
                targets,
                target=_TARGET,
                cutoff=cutoff,
                dataset_version="market-v2",
            )
            manifests.append(dataset.manifest)
            for kind in BaselineKind:
                model_evaluations = run_walk_forward(
                    dataset.rows,
                    kind=kind,
                    config=config,
                )
                if not model_evaluations:
                    continue
                evaluations.extend(model_evaluations)
                results.append(
                    BaselineResult(
                        instrument=ordered[0].instrument.canonical,
                        target=_TARGET.value,
                        model=kind.value,
                        forecast_metrics=evaluate_forecasts(model_evaluations),
                    )
                )
                charts.append(
                    (
                        f"{ordered[0].instrument.symbol.lower()}-{_TARGET.value}-{kind.value}.svg",
                        render_forecast_svg(
                            model_evaluations,
                            title=(
                                f"{ordered[0].instrument.symbol} {_TARGET.value} "
                                f"{kind.value}: actual vs P50"
                            ),
                        ),
                    )
                )
        if not results:
            raise ValueError("no complete walk-forward folds were produced")
        combined_hash = sha256(
            "".join(sorted(manifest.dataset_sha256 for manifest in manifests)).encode()
        ).hexdigest()
        return BaselineExperiment(
            dataset_manifests=tuple(manifests),
            evaluations=tuple(evaluations),
            results=tuple(results),
            report_markdown=render_baseline_report(results, dataset_sha256=combined_hash),
            charts=tuple(charts),
        )
