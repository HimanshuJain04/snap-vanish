import pytest

from snap_vanish.timeline import EffectState, EffectTimeline, EffectTimings

TIMINGS = EffectTimings(dissolve_ms=3000, gone_ms=5000, return_ms=500, snap_lockout_ms=2000)
SNAP_MS = 10_000
RETURNED_MS = SNAP_MS + 3000 + 5000 + 500


def snapped_timeline() -> EffectTimeline:
    timeline = EffectTimeline(TIMINGS)
    assert timeline.on_snap(SNAP_MS)
    return timeline


def test_starts_live() -> None:
    assert EffectTimeline(TIMINGS).at(0).state is EffectState.LIVE


@pytest.mark.parametrize(
    ("timestamp_ms", "state", "progress"),
    [
        (SNAP_MS, EffectState.DISSOLVING, 0.0),
        (SNAP_MS + 1500, EffectState.DISSOLVING, 0.5),
        (SNAP_MS + 3000, EffectState.GONE, 0.0),
        (SNAP_MS + 5500, EffectState.GONE, 0.5),
        (SNAP_MS + 8000, EffectState.RETURNING, 0.0),
        (SNAP_MS + 8250, EffectState.RETURNING, 0.5),
        (RETURNED_MS, EffectState.LIVE, 0.0),
    ],
)
def test_snap_runs_dissolve_gone_return_live(
    timestamp_ms: int, state: EffectState, progress: float
) -> None:
    moment = snapped_timeline().at(timestamp_ms)

    assert moment.state is state
    assert moment.progress == pytest.approx(progress)


@pytest.mark.parametrize("offset_ms", [0, 2999, 3000, 7999, 8000, 8499])
def test_snaps_are_ignored_while_the_effect_runs(offset_ms: int) -> None:
    timeline = snapped_timeline()

    assert not timeline.on_snap(SNAP_MS + offset_ms)
    assert timeline.at(SNAP_MS + offset_ms).state is not EffectState.LIVE


def test_snaps_are_ignored_for_the_lockout_after_returning() -> None:
    timeline = snapped_timeline()

    assert not timeline.on_snap(RETURNED_MS + 1999)
    assert timeline.at(RETURNED_MS + 1999).state is EffectState.LIVE


def test_snap_after_the_lockout_starts_again() -> None:
    timeline = snapped_timeline()

    assert timeline.on_snap(RETURNED_MS + 2000)
    assert timeline.at(RETURNED_MS + 2000).state is EffectState.DISSOLVING


def test_elapsed_since_snap() -> None:
    assert snapped_timeline().at(SNAP_MS + 1234).elapsed_ms == 1234
