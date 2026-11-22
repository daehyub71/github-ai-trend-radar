"""주 경계 (SPEC §4 · D31) — star-trend 와 같은 경계다(star-trend 결정 18 · 72).

- 2026-11-08 주까지: 일요일 ~ 토요일, 이름은 시작 일요일.
- 2026-11-14 주부터: 토요일 ~ 금요일, 이름은 시작 토요일. 11-14 하루는 두 주에 겹친다.

하루 경계는 UTC 0시(KST 09시)다. 「지난주 · N주 전」은 날짜 산술(7일)로 세지 않고 이 모듈의 함수로만
센다 — 전환점에서는 앞 주와 6일 차이다.
"""

from collections.abc import Iterable
from datetime import date, timedelta

CUTOVER = date(2026, 11, 14)  # 첫 새 주(토요일)
LAST_OLD = date(2026, 11, 8)  # 마지막 옛 주(일요일) — 11-14 까지
_SATURDAY = 5  # date.weekday(): 월=0 … 일=6


def week_start(d: date) -> date:
    """d 가 속한 주의 시작일 — 전환점 앞은 일요일, 전환점부터는 토요일(11-14 는 새 주)."""
    if d >= CUTOVER:
        return d - timedelta(days=(d.weekday() - _SATURDAY) % 7)
    return d - timedelta(days=(d.weekday() + 1) % 7)


def week_end(week: date) -> date:
    """주의 마지막 날(포함) — 옛 주는 토요일, 새 주는 금요일."""
    return week + timedelta(days=6)


def previous_week(week: date) -> date:
    """바로 앞 주. 첫 새 주(11-14)의 앞 주는 마지막 옛 주(11-08)다."""
    _require_start(week)
    return week_start(week - timedelta(days=1))


def weeks_ago(week: date, k: int) -> date:
    """k 주 전의 주 (k=0 이면 그 주)."""
    if k < 0:
        raise ValueError(f"k 는 0 이상이어야 한다: {k}")
    _require_start(week)
    for _ in range(k):
        week = previous_week(week)
    return week


def weeks_back(week: date, n: int) -> list[date]:
    """week 바로 앞의 n 주, 오래된 주부터."""
    return [weeks_ago(week, k) for k in range(n, 0, -1)]


def weeks_between(a: date, b: date) -> int:
    """a 주에서 b 주까지 몇 주인가(b 가 뒤면 양수). 전환점을 지나도 주 단위로 센다."""
    return _ordinal(b) - _ordinal(a)


def contains(week: date, d: date) -> bool:
    """d 가 week 주(7일)에 드는가. 11-14 는 11-08 주와 11-14 주 모두에 든다."""
    return week <= d <= week_end(week)


def weeks_containing(d: date, weeks: Iterable[date]) -> list[date]:
    """weeks 가운데 d 가 드는 주 — 수집기가 글 · PR · 다운로드 날짜를 주에 넣을 때 쓴다(겹친 11-14 는 둘)."""
    return [w for w in weeks if contains(w, d)]


def parse_week(text: str) -> date:
    """'YYYY-MM-DD' → 주 시작일. 전환점 앞은 일요일, 전환점부터는 토요일이 아니면 ValueError."""
    d = date.fromisoformat(text)
    _require_start(d)
    return d


def target_week(today: date) -> date:
    """주간 실행이 처리할 주 — 오늘(UTC 날짜) 기준 마지막으로 끝난 주."""
    week = previous_week(week_start(today))
    if week_end(week) >= today:  # 전환점 당일(11-14)만 — 11-08 주는 그날 끝난다
        week = previous_week(week)
    return week


def _ordinal(week: date) -> int:
    """주 순번 — 마지막 옛 주가 0, 첫 새 주가 1."""
    _require_start(week)
    if week >= CUTOVER:
        return (week - CUTOVER).days // 7 + 1
    return (week - LAST_OLD).days // 7


def _require_start(d: date) -> None:
    if week_start(d) != d:
        kind = "토요일" if d >= CUTOVER else "일요일"
        raise ValueError(f"주 이름은 {kind}이어야 한다(D31 — {CUTOVER.isoformat()} 부터 토요일): "
                         f"{d.isoformat()}")
