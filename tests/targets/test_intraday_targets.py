from datetime import UTC, datetime, timedelta

import pytest

from marketpulse.contracts.forecasts import ForecastTarget
from marketpulse.targets.realized_volatility import build_intraday_realized_targets
from tests.factories import make_hourly_candles, make_minute_candles


def test_intraday_targets_build_15_minute_log_realized_variance() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = make_minute_candles(20, start=start)

    targets = build_intraday_realized_targets(candles)

    assert len(targets) == 5
    first = targets[0]
    assert first.target is ForecastTarget.LOG_REALIZED_VARIANCE_15M
    assert first.target_start == candles[0].close_time
    assert first.target_end - first.target_start == timedelta(minutes=15)
    assert first.computed_at >= first.target_end


def test_intraday_targets_skip_gapped_windows() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = list(make_minute_candles(20, start=start))
    del candles[18]

    targets = build_intraday_realized_targets(tuple(candles))

    assert 0 < len(targets) < 5
    assert all(
        target.target_end - target.target_start == timedelta(minutes=15) for target in targets
    )


def test_intraday_targets_reject_wrong_interval_horizon_and_short_series() -> None:
    with pytest.raises(ValueError, match="one-minute"):
        build_intraday_realized_targets(make_hourly_candles(20))
    with pytest.raises(ValueError, match="15-minute"):
        build_intraday_realized_targets(make_minute_candles(20), horizon_minutes=30)
    with pytest.raises(ValueError, match="not enough"):
        build_intraday_realized_targets(make_minute_candles(15))
