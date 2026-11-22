from datetime import date

import pytest

from radar.core.weeks import parse_week, week_end, week_start, weeks_back


def test_weeks_start_is_sunday():
    assert week_start(date(2026, 11, 1)) == date(2026, 11, 1)   # 일요일
    assert week_start(date(2026, 11, 7)) == date(2026, 11, 1)   # 토요일
    assert week_start(date(2026, 11, 9)) == date(2026, 11, 8)   # 월요일


def test_weeks_end_is_saturday():
    assert week_end(date(2026, 11, 1)) == date(2026, 11, 7)


def test_weeks_back_oldest_first():
    assert weeks_back(date(2026, 11, 1), 3) == [date(2026, 10, 11), date(2026, 10, 18), date(2026, 10, 25)]


def test_weeks_parse_rejects_non_sunday():
    assert parse_week("2026-11-01") == date(2026, 11, 1)
    with pytest.raises(ValueError):
        parse_week("2026-11-02")


def test_weeks_target_week_is_last_complete_week():
    from datetime import date

    from radar.core.weeks import target_week

    assert target_week(date(2026, 11, 16)) == date(2026, 11, 8)   # 월요일 → 지난 일~토
    assert target_week(date(2026, 11, 15)) == date(2026, 11, 8)   # 일요일 당일은 그 주가 막 시작
    assert target_week(date(2026, 11, 14)) == date(2026, 11, 1)


# --- D31(star-trend 결정 72): 2026-11-14 주부터 토요일 ~ 금요일 ---


def test_weeks_cutover_is_the_first_saturday_week():
    from radar.core.weeks import CUTOVER

    assert CUTOVER == date(2026, 11, 14) and CUTOVER.weekday() == 5


def test_weeks_start_is_saturday_from_the_cutover():
    assert week_start(date(2026, 11, 14)) == date(2026, 11, 14)   # 토 — 그 자체
    assert week_start(date(2026, 11, 20)) == date(2026, 11, 14)   # 금
    assert week_start(date(2026, 11, 22)) == date(2026, 11, 21)   # 일
    assert week_start(date(2026, 11, 13)) == date(2026, 11, 8)    # 전환점 앞은 일요일


def test_weeks_end_is_six_days_after_start():
    assert week_end(date(2026, 11, 8)) == date(2026, 11, 14)
    assert week_end(date(2026, 11, 14)) == date(2026, 11, 20)


def test_weeks_parse_accepts_saturday_names_from_the_cutover():
    assert parse_week("2026-11-08") == date(2026, 11, 8)
    assert parse_week("2026-11-14") == date(2026, 11, 14)
    assert parse_week("2026-11-21") == date(2026, 11, 21)
    for bad in ("2026-11-07", "2026-11-15", "2026-11-20"):
        with pytest.raises(ValueError):
            parse_week(bad)


def test_weeks_previous_and_ago_cross_the_cutover():
    from radar.core.weeks import previous_week, weeks_ago

    assert previous_week(date(2026, 11, 14)) == date(2026, 11, 8)    # 6일 차이
    assert previous_week(date(2026, 11, 21)) == date(2026, 11, 14)
    assert previous_week(date(2026, 11, 8)) == date(2026, 11, 1)
    assert weeks_ago(date(2026, 11, 21), 0) == date(2026, 11, 21)
    assert weeks_ago(date(2026, 11, 21), 2) == date(2026, 11, 8)
    assert weeks_ago(date(2026, 11, 28), 4) == date(2026, 11, 1)
    with pytest.raises(ValueError):
        previous_week(date(2026, 11, 15))


def test_weeks_back_crosses_the_cutover_oldest_first():
    assert weeks_back(date(2026, 11, 28), 4) == [date(2026, 11, 1), date(2026, 11, 8), date(2026, 11, 14),
                                                 date(2026, 11, 21)]


def test_weeks_between_counts_weeks_not_days():
    from radar.core.weeks import weeks_between

    assert weeks_between(date(2026, 11, 1), date(2026, 11, 14)) == 2
    assert weeks_between(date(2026, 8, 30), date(2026, 11, 14)) == 11


def test_weeks_contains_the_overlap_day_in_both_weeks():
    from radar.core.weeks import contains

    assert contains(date(2026, 11, 8), date(2026, 11, 14))
    assert contains(date(2026, 11, 14), date(2026, 11, 14))
    assert not contains(date(2026, 11, 14), date(2026, 11, 21))
    assert not contains(date(2026, 11, 14), date(2026, 11, 13))


def test_weeks_target_week_after_the_cutover():
    from radar.core.weeks import target_week

    assert target_week(date(2026, 11, 22)) == date(2026, 11, 14)   # 일요일 — 전환 뒤 첫 실행, 지난주는 11-08
    assert target_week(date(2026, 11, 21)) == date(2026, 11, 14)   # 토(UTC) — 일 07:00 KST 실행의 UTC 날짜
    assert target_week(date(2026, 11, 28)) == date(2026, 11, 21)
    assert target_week(date(2026, 11, 29)) == date(2026, 11, 21)
    assert target_week(date(2026, 11, 27)) == date(2026, 11, 14)


def test_weeks_containing_puts_the_overlap_day_in_both_weeks():
    # 수집기가 글 · PR · 다운로드 날짜를 주에 넣을 때 쓴다(D31)
    from radar.core.weeks import weeks_containing

    wanted = [date(2026, 11, 1), date(2026, 11, 8), date(2026, 11, 14)]
    assert weeks_containing(date(2026, 11, 14), wanted) == [date(2026, 11, 8), date(2026, 11, 14)]
    assert weeks_containing(date(2026, 11, 13), wanted) == [date(2026, 11, 8)]
    assert weeks_containing(date(2026, 11, 21), wanted) == []
