from dataclasses import dataclass
from enum import Enum


class EffectState(Enum):
    LIVE = "live"
    DISSOLVING = "dissolving"
    GONE = "gone"
    RETURNING = "returning"


@dataclass(frozen=True)
class EffectTimings:
    dissolve_ms: int = 3000
    gone_ms: int = 5000
    return_ms: int = 500
    snap_lockout_ms: int = 2000


@dataclass(frozen=True)
class Moment:
    """`progress` runs 0 to 1 through the current state; `elapsed_ms` counts from the snap."""

    state: EffectState
    progress: float
    elapsed_ms: int


LIVE_MOMENT = Moment(EffectState.LIVE, 0.0, 0)


@dataclass
class EffectTimeline:
    """Snap to dissolve, gone, return, live. Snaps are ignored until live and the lockout ends."""

    timings: EffectTimings

    def __post_init__(self) -> None:
        self.snap_ms: int | None = None

    def on_snap(self, timestamp_ms: int) -> bool:
        """True when the snap starts the effect; False when it is ignored."""
        if self.snap_ms is not None and timestamp_ms < self._lockout_end_ms(self.snap_ms):
            return False
        self.snap_ms = timestamp_ms
        return True

    def at(self, timestamp_ms: int) -> Moment:
        if self.snap_ms is None:
            return LIVE_MOMENT
        elapsed_ms = timestamp_ms - self.snap_ms
        offset_ms = elapsed_ms
        for state, duration_ms in (
            (EffectState.DISSOLVING, self.timings.dissolve_ms),
            (EffectState.GONE, self.timings.gone_ms),
            (EffectState.RETURNING, self.timings.return_ms),
        ):
            if offset_ms < duration_ms:
                return Moment(state, offset_ms / duration_ms, elapsed_ms)
            offset_ms -= duration_ms
        return LIVE_MOMENT

    def _lockout_end_ms(self, snap_ms: int) -> int:
        timings = self.timings
        return (
            snap_ms
            + timings.dissolve_ms
            + timings.gone_ms
            + timings.return_ms
            + timings.snap_lockout_ms
        )
