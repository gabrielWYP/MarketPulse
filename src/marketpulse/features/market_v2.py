"""Deterministic one-minute price/volume features for short-horizon forecasts."""

import math
from collections.abc import Sequence
from statistics import fmean, pstdev

from marketpulse.contracts.features import FeatureSnapshot
from marketpulse.contracts.market import Candle, CandleInterval
from marketpulse.targets.realized_volatility import log_realized_variance

_MIN_HISTORY = 60
_PARKINSON_WINDOW = 15
_VOLUME_WINDOW = 15


def build_market_v2_features(candles: Sequence[Candle]) -> tuple[FeatureSnapshot, ...]:
    """Build trailing-only features after 60 complete one-minute returns."""
    ordered = tuple(sorted(candles, key=lambda candle: candle.open_time))
    _validate_series(ordered)
    snapshots: list[FeatureSnapshot] = []
    for index in range(_MIN_HISTORY, len(ordered)):
        window = ordered[index - _MIN_HISTORY : index + 1]
        current = window[-1]
        closes = [float(candle.close) for candle in window]
        volumes = [float(candle.volume) for candle in window[-_VOLUME_WINDOW:]]
        volume_std = pstdev(volumes)
        volume_zscore = 0.0 if volume_std == 0 else (volumes[-1] - fmean(volumes)) / volume_std
        parkinson_variance = fmean(
            math.log(float(candle.high) / float(candle.low)) ** 2 / (4 * math.log(2))
            for candle in window[-_PARKINSON_WINDOW:]
        )
        availability_time = max(candle.available_at for candle in window)
        snapshots.append(
            FeatureSnapshot(
                instrument=current.instrument,
                feature_time=current.close_time,
                availability_time=availability_time,
                prediction_time=availability_time,
                feature_set_version="market_v2",
                features={
                    "log_return_1m": math.log(closes[-1] / closes[-2]),
                    "log_return_5m": math.log(closes[-1] / closes[-6]),
                    "log_return_15m": math.log(closes[-1] / closes[-16]),
                    "log_return_60m": math.log(closes[-1] / closes[0]),
                    "log_realized_variance_5m": log_realized_variance(closes[-6:]),
                    "log_realized_variance_15m": log_realized_variance(closes[-16:]),
                    "log_realized_variance_60m": log_realized_variance(closes),
                    "parkinson_variance_15m": parkinson_variance,
                    "volume_zscore_15m": volume_zscore,
                    "range_fraction_1m": (float(current.high) - float(current.low))
                    / float(current.close),
                },
            )
        )
    return tuple(snapshots)


def _validate_series(candles: Sequence[Candle]) -> None:
    if len(candles) <= _MIN_HISTORY:
        raise ValueError("market_v2 requires at least 61 one-minute candles")
    first = candles[0]
    if any(
        candle.instrument != first.instrument or candle.interval is not first.interval
        for candle in candles
    ):
        raise ValueError("feature input must contain one instrument and interval")
    if first.interval is not CandleInterval.ONE_MINUTE:
        raise ValueError("market_v2 requires one-minute candles")
    if len({candle.open_time for candle in candles}) != len(candles):
        raise ValueError("feature input cannot contain duplicate open_time values")
