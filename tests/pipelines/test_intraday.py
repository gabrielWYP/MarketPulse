from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from marketpulse.backtesting.walk_forward import WalkForwardConfig
from marketpulse.contracts.forecasts import ForecastTarget
from marketpulse.contracts.instruments import INITIAL_UNIVERSE
from marketpulse.contracts.market import CandleInterval
from marketpulse.ingestion.binance_usdm import BinanceUsdMClient
from marketpulse.pipelines.intraday import IntradayPipeline
from marketpulse.storage.blobs import LocalBlobStore
from marketpulse.storage.parquet_lake import RawCandleLake
from tests.factories import make_minute_candles
from tests.ingestion.test_binance_usdm import exchange_info, kline

INTERVAL_MS = 60_000


def test_intraday_backfill_fetches_validates_and_persists_minute_candles(tmp_path: Path) -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("exchangeInfo"):
            return httpx.Response(200, json=exchange_info())
        return httpx.Response(
            200,
            json=[
                kline(start, duration_ms=INTERVAL_MS),
                kline(start + timedelta(minutes=1), "101", duration_ms=INTERVAL_MS),
            ],
        )

    http = httpx.Client(transport=httpx.MockTransport(handler), base_url="https://example.test")
    pipeline = IntradayPipeline(
        BinanceUsdMClient(client=http, clock=lambda: start + timedelta(minutes=3)),
        RawCandleLake(LocalBlobStore(tmp_path)),
    )

    result = pipeline.backfill(
        INITIAL_UNIVERSE[0],
        start=start,
        end=start + timedelta(minutes=2),
    )

    assert len(result.candles) == 2
    assert result.quality.interval is CandleInterval.ONE_MINUTE
    assert result.manifests[0].interval is CandleInterval.ONE_MINUTE
    assert "interval=1m" in result.manifests[0].object_path
    assert "marketpulse_missing_candles" in pipeline.metrics.render().decode()


def test_intraday_baselines_report_and_manifests() -> None:
    candles = make_minute_candles(240)
    dummy_http = httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(500)),
        base_url="https://example.test",
    )
    pipeline = IntradayPipeline(
        BinanceUsdMClient(client=dummy_http),
        RawCandleLake(LocalBlobStore(Path("/tmp/marketpulse-unused-test-store"))),
    )

    experiment = pipeline.run_baselines(
        candles,
        cutoff=candles[-1].ingested_at,
        walk_forward=WalkForwardConfig(60, 30, 30, 15, 60),
    )

    assert len(experiment.dataset_manifests) == 1
    manifest = experiment.dataset_manifests[0]
    assert manifest.dataset_version == "market-v2"
    assert manifest.target is ForecastTarget.LOG_REALIZED_VARIANCE_15M
    assert len(experiment.results) == 3
    assert {result.model for result in experiment.results} == {
        "persistence",
        "rolling_mean",
        "ewma",
    }
    assert all(result.target == "log_realized_variance_15m" for result in experiment.results)
    assert len(experiment.evaluations) == 270
    assert all(row.forecast.horizon_minutes == 15 for row in experiment.evaluations)
    assert "forecast baseline report" in experiment.report_markdown
    assert "ewma" in experiment.report_markdown
    assert "log_realized_variance_15m" in experiment.report_markdown
    assert any(name.endswith("log_realized_variance_15m-ewma.svg") for name, _ in experiment.charts)


def test_intraday_baselines_reject_missing_folds() -> None:
    candles = make_minute_candles(80)
    pipeline = IntradayPipeline(
        BinanceUsdMClient(
            client=httpx.Client(
                transport=httpx.MockTransport(lambda _: httpx.Response(500)),
                base_url="https://example.test",
            )
        ),
        RawCandleLake(LocalBlobStore(Path("/tmp/marketpulse-unused-test-store"))),
    )

    try:
        pipeline.run_baselines(candles, cutoff=candles[-1].ingested_at)
    except ValueError as error:
        assert "no complete walk-forward folds" in str(error)
    else:
        raise AssertionError("expected ValueError for missing folds")
