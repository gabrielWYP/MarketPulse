import math

import pytest

from marketpulse.contracts.instruments import INITIAL_UNIVERSE
from marketpulse.features.market_v2 import build_market_v2_features
from tests.factories import make_hourly_candles, make_minute_candles

EXPECTED_KEYS = {
    "log_return_1m",
    "log_return_5m",
    "log_return_15m",
    "log_return_60m",
    "log_realized_variance_5m",
    "log_realized_variance_15m",
    "log_realized_variance_60m",
    "parkinson_variance_15m",
    "volume_zscore_15m",
    "range_fraction_1m",
}


def test_market_v2_uses_trailing_minute_windows() -> None:
    candles = make_minute_candles(62)

    snapshots = build_market_v2_features(candles)

    assert len(snapshots) == 2
    first = snapshots[0]
    assert first.feature_set_version == "market_v2"
    assert first.feature_time == candles[60].close_time
    assert first.availability_time == max(candle.available_at for candle in candles[:61])
    assert first.prediction_time == first.availability_time
    assert set(first.features) == EXPECTED_KEYS
    assert all(math.isfinite(value) for value in first.features.values())


def test_market_v2_rejects_short_wrong_interval_and_duplicate_series() -> None:
    with pytest.raises(ValueError, match="61"):
        build_market_v2_features(make_minute_candles(60))
    with pytest.raises(ValueError, match="one-minute"):
        build_market_v2_features(make_hourly_candles(62))

    candles = make_minute_candles(61)
    with pytest.raises(ValueError, match="duplicate"):
        build_market_v2_features((*candles[:-1], candles[-2]))

    other = make_minute_candles(61, instrument=INITIAL_UNIVERSE[1])
    with pytest.raises(ValueError, match="one instrument"):
        build_market_v2_features((*candles[:-1], other[-1]))
