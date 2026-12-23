"""The limits in Kimi's answer about a coding plan. Nothing here goes online or knows of a key.

Kimi tells most limits twice: as counts (`limits`, `usage`) and as a share (`usages`). The counts are what it goes by
when it refuses a request, while the shares of the five hours and the week have been stuck at zero for many people
since September 2026 (MoonshotAI/kimi-code issue 3908). So a count is taken wherever there is one.
"""
from datetime import datetime
import math

FIVE_HOURS = 5 * 3600
UNITS = {"SECOND": 1, "MINUTE": 60, "HOUR": 3600, "DAY": 86400}


def _number(value):
    """A finite number, also one that Kimi writes as text, or None."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _moment(value):
    """A time with its zone, or None."""
    try:
        moment = datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None
    return moment if moment is not None and moment.tzinfo else None


def _counted(row):
    """How much of a counted limit is used, in percent, and when it resets. None where the counts do not tell.

    Kimi leaves out whichever of `used` and `remaining` is zero.
    """
    if not isinstance(row, dict):
        return None
    limit, used, left = (_number(row.get(name)) for name in ("limit", "used", "remaining"))
    if limit is None or limit <= 0 or (used is None and left is None):
        return None
    used = limit - left if used is None else used
    return (max(0.0, used * 100 / limit), _moment(row.get("resetTime")))


def _shared(row):
    """The same of a limit that is told as a share."""
    ratio = _number(row.get("used_ratio")) if isinstance(row, dict) else None
    return None if ratio is None or ratio < 0 else (ratio * 100, _moment(row.get("reset_time")))


def _length(row):
    """How long a counted limit lasts, in seconds, or None."""
    window = row.get("window") if isinstance(row, dict) else None
    if not isinstance(window, dict):
        return None
    duration, unit = _number(window.get("duration")), UNITS.get(str(window.get("timeUnit")).removeprefix("TIME_UNIT_"))
    return duration * unit if duration is not None and unit else None


def windows(answer):
    """Each limit of the plan, the shorter one first: its name, how much is used in percent, and when it resets.

    An older plan has five hours, a week and a month; a newer one has no week.
    """
    if not isinstance(answer, dict):
        raise ValueError("Kimi's answer is not an object")
    rows, shares = answer.get("limits"), answer.get("usages")
    shares = shares if isinstance(shares, dict) else {}
    five = next((row.get("detail") for row in rows if _length(row) == FIVE_HOURS), None) if isinstance(rows, list) else None
    told = (("Current 5h", _counted(five) or _shared(shares.get("limit_5h"))),
            ("Current week", _counted(answer.get("usage")) or _shared(shares.get("limit_7d"))),
            ("Current month", _shared(shares.get("limit_month_total"))))
    return [(name, *limit) for name, limit in told if limit is not None]
