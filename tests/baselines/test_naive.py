from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest

from marketpulse.baselines.naive import BaselineKind, forecast_baseline
from marketpulse.contracts.datasets import TrainingRow
from marketpulse.contracts.forecasts import ForecastTarget
from marketpulse.contracts.instruments import INITIAL_UNIVERSE

TARGET = ForecastTarget.LOG_REALIZED_VARIANCE_24H
START = datetime(2026, 1, 1, tzinfo=UTC)


def training_rows(values: Sequence[float]) -> tuple[TrainingRow, ...]:
    return tuple(
        TrainingRow(
            instrument=INITIAL_UNIVERSE[0],
            prediction_time=START + timedelta(hours=index),
            feature_time=START + timedelta(hours=index - 1),
            feature_availability_time=START + timedelta(hours=index - 1),
            target_computed_at=START + timedelta(hours=index + 24),
            target=TARGET,
            features={"x": 1.0},
            value=value,
        )
        for index, value in enumerate(values)
    )


def eval_row() -> TrainingRow:
    prediction_time = START + timedelta(hours=30)
    return TrainingRow(
        instrument=INITIAL_UNIVERSE[0],
        prediction_time=prediction_time,
        feature_time=prediction_time - timedelta(hours=1),
        feature_availability_time=prediction_time - timedelta(hours=1),
        target_computed_at=prediction_time + timedelta(hours=24),
        target=TARGET,
        features={"x": 1.0},
        value=0.0,
    )


def test_ewma_known_value_with_explicit_span() -> None:
    forecast = forecast_baseline(
        training_rows([1.0, 2.0, 3.0, 4.0, 5.0]),
        eval_row(),
        kind=BaselineKind.EWMA,
        rolling_window=5,
        ewma_span=3,
    )

    assert BaselineKind.EWMA.value == "ewma"
    assert forecast.model_version == "ewma-v1"
    assert forecast.horizon_minutes == 1440
    assert forecast.p10 == pytest.approx(5.2125)
    assert forecast.p50 == pytest.approx(5.6875)
    assert forecast.p90 == pytest.approx(5.9)


def test_ewma_uses_rolling_window_as_default_span() -> None:
    rows = training_rows([1.0, 2.0, 3.0, 4.0, 5.0])
    default = forecast_baseline(rows, eval_row(), kind=BaselineKind.EWMA, rolling_window=7)
    explicit = forecast_baseline(
        rows, eval_row(), kind=BaselineKind.EWMA, rolling_window=7, ewma_span=7
    )
    other_span = forecast_baseline(
        rows, eval_row(), kind=BaselineKind.EWMA, rolling_window=7, ewma_span=3
    )

    assert default == explicit
    assert default != other_span


def test_ewma_rejects_span_below_two() -> None:
    with pytest.raises(ValueError, match="at least two"):
        forecast_baseline(
            training_rows([1.0, 2.0, 3.0]),
            eval_row(),
            kind=BaselineKind.EWMA,
            rolling_window=3,
            ewma_span=1,
        )


def test_persistence_and_rolling_mean_outputs_are_unchanged() -> None:
    rows = training_rows([1.0, 2.0, 3.0, 4.0, 5.0])
    persistence = forecast_baseline(
        rows, eval_row(), kind=BaselineKind.PERSISTENCE, rolling_window=5
    )
    rolling_mean = forecast_baseline(
        rows, eval_row(), kind=BaselineKind.ROLLING_MEAN, rolling_window=5
    )

    assert (persistence.p10, persistence.p50, persistence.p90) == (6.0, 6.0, 6.0)
    assert persistence.model_version == "persistence-v1"
    assert rolling_mean.p10 == pytest.approx(4.15)
    assert rolling_mean.p50 == pytest.approx(4.75)
    assert rolling_mean.p90 == pytest.approx(5.35)
    assert rolling_mean.model_version == "rolling_mean-v1"
