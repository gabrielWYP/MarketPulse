# Design: intraday 1-minute volatility track

## Technical Approach

Add interval-aware primitives to shared modules (contracts, ingestion, quality)
without changing hourly defaults, then add dedicated intraday modules
(`market_v2` features, 15m target builder, `IntradayPipeline`) and the
`intraday-run` CLI. The one shared contract change is `QuantileForecast`:
`horizon_hours` becomes `horizon_minutes` because 15 minutes cannot be
represented as integer hours; `ForecastTarget.horizon_minutes` centralizes the
mapping and `trading.py` changes only its timedelta/annualization arithmetic
(same numbers for 24h).

## Architecture Decisions

| Decision | Alternatives (tradeoff) | Choice | Rationale |
|---|---|---|---|
| C1 vs intraday pipeline | parameterize C1Pipeline with interval/features/targets | new `IntradayPipeline`, keep C1 intact | zero regression risk for hourly artifacts; intraday has different target set (variance only) and defaults |
| Horizon representation | add nullable `horizon_minutes` alongside `horizon_hours`; float hours | replace with `horizon_minutes` | single canonical field; target already encodes horizon; 24h = 1440 |
| Target scope | add forward-return 15m + trading metrics | variance target only | user goal is volatility forecasting; trading diagnostic adds cost assumptions for no need |
| Feature set | reuse `market_v1` with 1m candles | new `market_v2` | v1 windows are hour-specific; v2 windows in minutes (1/5/15/60m), 61-candle lookback |
| Interval duration | duplicated constants | `interval_duration(interval)` in contracts.market | single source for ingestion, quality, range validation |
| 1m pipeline default config | same defaults as hourly rows | 7d train, 1d test/step, purge 15, rolling window 1440 | row-count defaults are minute-based and bounded |

## Data Flow

    Binance klines(interval=1m) -> validate_candles(interval=1m) -> RawCandleLake (interval=1m partitions)
      -> build_market_v2_features (61x1m) -> build_intraday_realized_targets (15m RV)
      -> build_training_dataset(target=LOG_REALIZED_VARIANCE_15M, dataset_version=market-v2)
      -> run_walk_forward(kind in BaselineKind) -> BaselineResult + report/SVG

## File Changes

| File | Action | Description |
|---|---|---|
| `src/marketpulse/contracts/market.py` | Modify | `ONE_MINUTE`, `interval_duration` |
| `src/marketpulse/contracts/forecasts.py` | Modify | `LOG_REALIZED_VARIANCE_15M`, target `horizon_minutes`, `QuantileForecast.horizon_minutes` |
| `src/marketpulse/ingestion/binance_usdm.py` | Modify | `fetch_closed_candles(interval=...)`; hourly wrapper unchanged |
| `src/marketpulse/quality/candles.py` | Modify | interval-aware validation (default `ONE_HOUR`) |
| `src/marketpulse/targets/realized_volatility.py` | Modify | `build_intraday_realized_targets` |
| `src/marketpulse/features/market_v1.py` | Modify | reject non-hourly candles |
| `src/marketpulse/features/market_v2.py` | Create | 1m feature builder |
| `src/marketpulse/baselines/naive.py` | Modify | horizon from target |
| `src/marketpulse/backtesting/trading.py` | Modify | minute-based horizon arithmetic |
| `src/marketpulse/pipelines/intraday.py` | Create | `IntradayPipeline` |
| `src/marketpulse/cli.py` | Modify | `intraday-run`, `_parse_utc_minute`, shared artifact writer |
| `src/marketpulse/*/__init__.py` | Modify | exports |
| `tests/factories.py` | Modify | `make_minute_candles` |
| `tests/**` | Create/Modify | unit/integration tests per spec |

## Interfaces / Contracts

```python
def interval_duration(interval: CandleInterval) -> timedelta: ...


class QuantileForecast(BaseModel):
    horizon_minutes: int = Field(gt=0, le=10080)
    ...


class ForecastTarget(StrEnum):
    ...
    LOG_REALIZED_VARIANCE_15M = "log_realized_variance_15m"

    @property
    def horizon_minutes(self) -> int: ...


def fetch_closed_candles(
    instrument,
    *,
    interval: CandleInterval = CandleInterval.ONE_HOUR,
    start: datetime,
    end: datetime,
    observed_at: datetime | None = None,
) -> tuple[Candle, ...]: ...


def validate_candles(
    candles,
    *,
    expected_start,
    expected_end,
    checked_at=None,
    missing_is_error=True,
    interval: CandleInterval = CandleInterval.ONE_HOUR,
) -> CandleQualityReport: ...


def build_intraday_realized_targets(
    candles: Sequence[Candle], *, horizon_minutes: int = 15
) -> tuple[RealizedTarget, ...]: ...


def build_market_v2_features(candles: Sequence[Candle]) -> tuple[FeatureSnapshot, ...]: ...


class IntradayPipeline:
    def backfill(self, instrument, *, start, end) -> BackfillResult: ...
    def run_baselines(self, candles, *, cutoff, walk_forward=None) -> BaselineExperiment: ...
```

## Testing Strategy

Strict TDD per requirement: RED test first, then implementation, then green.
- Regression guards for hourly ingestion/quality messages and persistence/
  rolling-mean values (BASE-1) remain.
- Differential check: 24h forecasts and trading metrics numerically identical
  after `horizon_minutes` rename (persistence/rolling/EWMA + trading policy).
- Small synthetic minute series (factories) for target/feature/pipeline tests;
  no network in unit tests (mock httpx for 1m ingestion/CLI).

## Migration / Rollout

No persistence migration: new `interval=1m` partition paths are additive.
`QuantileForecast` serialized shape changes (`horizon_hours` →
`horizon_minutes`); existing artifacts are local/ignored, tests updated. Hourly
C1 CLI/command is unchanged.
