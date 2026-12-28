"""Pure arithmetic for an hourly or on-demand report. No I/O or stored state."""
from dataclasses import dataclass
from datetime import datetime, timezone
from fractions import Fraction
from typing import Optional


@dataclass(frozen=True)
class Observation:
    time: datetime
    project: str
    rubric: str
    reset: Optional[datetime]
    progress: Optional[Fraction]
    used: Optional[Fraction]
    # True only for a whole-project score supported by comparable evidence.
    verified: bool = False
    rounded_progress: bool = False
    rounded_usage: bool = False
    window_start: Optional[datetime] = None


@dataclass(frozen=True)
class Result:
    progress_delta: Optional[Fraction] = None
    usage_delta: Optional[Fraction] = None
    efficiency: Optional[Fraction] = None
    required: Optional[Fraction] = None
    final_quota: Optional[Fraction] = None
    reserve_margin: Optional[Fraction] = None
    deficit: Optional[Fraction] = None


def _utc(value: Optional[datetime]) -> Optional[datetime]:
    if value is None or value.utcoffset() is None:
        return None
    return value.astimezone(timezone.utc)


def measure(previous: Observation, current: Observation) -> Result:
    """Accept paired samples only. Use Fraction for unrounded source values."""
    start, end = _utc(previous.time), _utc(current.time)
    if (start is None or end is None or end <= start or not previous.project
            or previous.project != current.project):
        return Result()

    progress = None
    if (previous.verified and current.verified and previous.rubric
            and previous.rubric == current.rubric
            and all(v is not None and 0 <= v <= 100 for v in (previous.progress, current.progress))):
        progress = Fraction(current.progress) - Fraction(previous.progress)
        if progress == 0 and (previous.rounded_progress or current.rounded_progress):
            progress = None

    usage = None
    reset = _utc(previous.reset)
    window_start = None
    for sample in (previous, current):
        if sample.window_start is None:
            continue
        boundary = _utc(sample.window_start)
        if boundary is None or boundary > start or (window_start is not None and boundary != window_start):
            return Result(progress)
        window_start = boundary
    if (reset is not None and reset == _utc(current.reset) and end < reset
            and all(v is not None and 0 <= v <= 100 for v in (previous.used, current.used))):
        usage = Fraction(current.used) - Fraction(previous.used)
        if usage < 0 or (usage == 0 and (previous.rounded_usage or current.rounded_usage)):
            usage = None

    if progress is None or usage is None or usage <= 0:
        return Result(progress, usage)
    efficiency = progress / usage
    if efficiency <= 0:
        return Result(progress, usage, efficiency)

    required = (100 - Fraction(current.progress)) / efficiency
    final_quota = 100 - Fraction(current.used) - required
    return Result(progress, usage, efficiency, required, final_quota,
                  final_quota - 30, max(Fraction(0), -final_quota))
