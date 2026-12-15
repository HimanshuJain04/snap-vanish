from collections.abc import Callable
from pathlib import Path

import pytest
from hand_poses import (
    OPEN,
    SNAP_CONTACT,
    SNAP_FOLLOW_THROUGH,
    brief_touch,
    drop_frames,
    face_scratch,
    pinch_index,
    play,
    point_then_open,
    release_without_middle_drop,
    slow_release,
    snap,
    thumbs_up,
    wave,
    with_still_hand,
)

from snap_vanish.hands import Frame
from snap_vanish.recording import read_recording
from snap_vanish.snap import count_snaps

RECORDINGS = sorted((Path(__file__).parent / "recordings").glob("*.jsonl"))
SNAP_RELEASE_MS = 600


@pytest.mark.parametrize("fps", [60, 30])
def test_snap_detected(fps: int) -> None:
    assert len(count_snaps(snap(fps))) == 1


def test_snap_reported_right_after_release() -> None:
    [snap_ms] = count_snaps(snap(60))

    assert SNAP_RELEASE_MS < snap_ms <= SNAP_RELEASE_MS + 100


def test_snap_survives_two_missing_frames() -> None:
    frames = drop_frames(snap(60), start_ms=SNAP_RELEASE_MS, count=2)

    assert len(count_snaps(frames)) == 1


def test_snap_survives_hand_lost_through_whole_flick() -> None:
    frames = drop_frames(snap(60), start_ms=SNAP_RELEASE_MS - 20, count=4)

    assert len(count_snaps(frames)) == 1


def test_two_hands_one_snaps() -> None:
    assert len(count_snaps(with_still_hand(snap(60)))) == 1


def test_cooldown_blocks_double_count() -> None:
    frames = play(
        60,
        [
            (0, OPEN),
            (300, OPEN),
            (400, SNAP_CONTACT),
            (600, SNAP_CONTACT),
            (650, SNAP_FOLLOW_THROUGH),
            (720, SNAP_CONTACT),
            (900, SNAP_CONTACT),
            (950, SNAP_FOLLOW_THROUGH),
            (1300, SNAP_FOLLOW_THROUGH),
        ],
    )

    assert len(count_snaps(frames)) == 1


def test_slow_release_is_not_a_snap() -> None:
    assert count_snaps(slow_release(60)) == []


def test_brief_touch_is_not_a_snap() -> None:
    assert count_snaps(brief_touch(60)) == []


@pytest.mark.parametrize("fps", [60, 30])
def test_release_without_middle_drop_is_not_a_snap(fps: int) -> None:
    assert count_snaps(release_without_middle_drop(fps)) == []


@pytest.mark.parametrize("fps", [60, 30])
@pytest.mark.parametrize(
    "gesture",
    [pinch_index, wave, thumbs_up, point_then_open, face_scratch],
    ids=lambda gesture: gesture.__name__,
)
def test_non_snap_gestures(gesture: Callable[[int], list[Frame]], fps: int) -> None:
    assert count_snaps(gesture(fps)) == []


@pytest.mark.skipif(not RECORDINGS, reason="no recordings in tests/recordings yet")
@pytest.mark.parametrize("path", RECORDINGS, ids=lambda path: path.stem)
def test_recorded_sessions(path: Path) -> None:
    header, frames = read_recording(path)

    assert len(count_snaps(frames)) == header.expected_snaps
