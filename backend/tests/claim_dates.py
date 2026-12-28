from datetime import timedelta
from itertools import count

from app.domain.reimbursement_policy import today_ist

_weekday_seq = count()
_weekend_seq = count()


def _recent_days(weekend: bool) -> list[str]:
    today = today_ist()
    days: list[str] = []
    for offset in range(30):
        candidate = today - timedelta(days=offset)
        is_weekend = candidate.weekday() >= 5
        if is_weekend == weekend:
            days.append(candidate.isoformat())
    return days


def unique_weekday() -> str:
    weekdays = _recent_days(weekend=False)
    return weekdays[next(_weekday_seq) % len(weekdays)]


def unique_weekend() -> str:
    weekends = _recent_days(weekend=True)
    return weekends[next(_weekend_seq) % len(weekends)]
