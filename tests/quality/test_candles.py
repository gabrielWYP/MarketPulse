from datetime import UTC, datetime, timedelta

import pytest

from marketpulse.contracts.instruments import INITIAL_UNIVERSE
from marketpulse.contracts.market import CandleInterval
from marketpulse.quality.candles import CandleQualityError, validate_candles
from tests.factories import make_hourly_candles, make_minute_candles


def test_valid_candle_range_has_no_findings() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = make_hourly_candles(3, start=start)

    report = validate_candles(
        candles,
        expected_start=start,
        expected_end=start + timedelta(hours=3),
        checked_at=start + timedelta(hours=4),
    )

    assert report.error_count == 0
    assert report.warning_count == 0
    assert report.freshness_seconds == 3600


def test_missing_candle_can_warn_or_block() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = make_hourly_candles(3, start=start)
    missing_middle = (candles[0], candles[2])

    warning = validate_candles(
        missing_middle,
        expected_start=start,
        expected_end=start + timedelta(hours=3),
        checked_at=start + timedelta(hours=3),
        missing_is_error=False,
    )
    assert warning.warning_count == 1
    assert warning.issues[0].code == "MISSING_CANDLE"

    with pytest.raises(CandleQualityError) as captured:
        validate_candles(
            missing_middle,
            expected_start=start,
            expected_end=start + timedelta(hours=3),
            checked_at=start + timedelta(hours=3),
        )
    assert captured.value.report.error_count == 1


def test_duplicate_candle_is_blocking() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = make_hourly_candles(2, start=start)

    with pytest.raises(CandleQualityError, match="blocking") as captured:
        validate_candles(
            (candles[0], candles[0], candles[1]),
            expected_start=start,
            expected_end=start + timedelta(hours=2),
            checked_at=start + timedelta(hours=2),
        )
    assert any(issue.code == "DUPLICATE_CANDLE" for issue in captured.value.report.issues)


def test_quality_rejects_empty_or_invalid_range() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError, match="empty"):
        validate_candles([], expected_start=start, expected_end=start + timedelta(hours=1))
    with pytest.raises(ValueError, match="earlier"):
        validate_candles(
            make_hourly_candles(1),
            expected_start=start,
            expected_end=start,
        )


def test_hourly_quality_messages_are_unchanged() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = make_hourly_candles(3, start=start)

    with pytest.raises(CandleQualityError) as missing:
        validate_candles(
            (candles[0], candles[2]),
            expected_start=start,
            expected_end=start + timedelta(hours=3),
            checked_at=start + timedelta(hours=3),
        )
    assert [issue.message for issue in missing.value.report.issues] == [
        "expected hourly candle is absent"
    ]

    other = make_hourly_candles(1, start=start, instrument=INITIAL_UNIVERSE[1])[0]
    with pytest.raises(CandleQualityError) as mixed:
        validate_candles(
            (candles[0], other),
            expected_start=start,
            expected_end=start + timedelta(hours=2),
            checked_at=start + timedelta(hours=2),
        )
    assert mixed.value.report.issues[0].message == (
        "batch contains multiple instruments or intervals"
    )

    bad = candles[1].model_copy(
        update={
            "close_time": candles[1].open_time + timedelta(hours=2),
            "available_at": candles[1].open_time + timedelta(hours=3),
            "ingested_at": candles[1].open_time + timedelta(hours=4),
        }
    )
    with pytest.raises(CandleQualityError) as cadence:
        validate_candles(
            (candles[0], bad),
            expected_start=start,
            expected_end=start + timedelta(hours=2),
            checked_at=start + timedelta(hours=3),
        )
    assert [issue.message for issue in cadence.value.report.issues] == [
        "hourly candle duration is not exactly one hour"
    ]

    with pytest.raises(ValueError, match=r"^expected range must align to UTC hours$"):
        validate_candles(
            candles,
            expected_start=start + timedelta(minutes=30),
            expected_end=start + timedelta(hours=3),
        )


def test_minute_quality_validates_cadence_coverage_and_alignment() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = make_minute_candles(3, start=start)

    report = validate_candles(
        candles,
        expected_start=start,
        expected_end=start + timedelta(minutes=3),
        checked_at=start + timedelta(minutes=4),
        interval=CandleInterval.ONE_MINUTE,
    )
    assert report.error_count == 0
    assert report.interval is CandleInterval.ONE_MINUTE
    assert report.freshness_seconds == 60

    with pytest.raises(CandleQualityError) as captured:
        validate_candles(
            (candles[0], candles[2]),
            expected_start=start,
            expected_end=start + timedelta(minutes=3),
            checked_at=start + timedelta(minutes=3),
            interval=CandleInterval.ONE_MINUTE,
        )
    assert any(issue.code == "MISSING_CANDLE" for issue in captured.value.report.issues)

    with pytest.raises(ValueError, match="1m"):
        validate_candles(
            candles,
            expected_start=start + timedelta(seconds=30),
            expected_end=start + timedelta(minutes=3),
            interval=CandleInterval.ONE_MINUTE,
        )
