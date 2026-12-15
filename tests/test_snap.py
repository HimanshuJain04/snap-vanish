from collections.abc import Callable
from pathlib import Path

import pytest
from hand_poses import (
    LEFT_ORIGIN,
    OPEN,
    SNAP_CONTACT,
    SNAP_FOLLOW_THROUGH,
    SNAP_RELEASE_MS,
    Pose,
    brief_touch,
    drifting,
    drop_frames,
    face_scratch,
    make_hand,
    pinch_index,
    play,
    point_then_open,
    release_without_middle_drop,
    slow_release,
    snap,
    thumbs_up,
    wave,
    with_extra_hand,
)

from snap_vanish.hands import Frame
from snap_vanish.recording import read_recording
from snap_vanish.snap import THUMB_TIP, count_snaps

RECORDINGS = sorted((Path(__file__).parent / "recordings").glob("*.jsonl"))
SLIGHTLY_APART: Pose = {**SNAP_CONTACT, THUMB_TIP: (-35, -75)}


@pytest.mark.parametrize("fps", [60, 30])
def test_snap_detected(fps: int) -> None:
    assert len(count_snaps(snap(fps))) == 1


def test_snap_reported_right_after_release() -> None:
    [snap_ms] = count_snaps(snap(60))

    assert SNAP_RELEASE_MS < snap_ms <= SNAP_RELEASE_MS + 100


def test_left_hand_snap_detected() -> None:
    assert len(count_snaps(snap(60, origin=LEFT_ORIGIN, side="Left"))) == 1


@pytest.mark.parametrize(("fps", "lost_frames"), [(60, 6), (30, 3)])
def test_snap_survives_hand_lost_for_100ms_during_flick(fps: int, lost_frames: int) -> None:
    frames = drop_frames(snap(fps), start_ms=SNAP_RELEASE_MS - 20, count=lost_frames)

    assert len(count_snaps(frames)) == 1


@pytest.mark.parametrize(("fps", "lost_frames"), [(60, 12), (30, 6)])
def test_hand_lost_for_200ms_resets(fps: int, lost_frames: int) -> None:
    frames = drop_frames(snap(fps), start_ms=SNAP_RELEASE_MS - 20, count=lost_frames)

    assert count_snaps(frames) == []


@pytest.mark.parametrize("fps", [60, 30])
def test_snap_detected_while_hand_moves_and_tracking_drops(fps: int) -> None:
    moving_snap = drifting(snap(fps), pixels_per_second=900)
    frames = drop_frames(moving_snap, start_ms=SNAP_RELEASE_MS - 20, count=round(fps / 10))

    assert len(count_snaps(frames)) == 1


def test_hand_lost_during_cooldown_does_not_count_twice() -> None:
    frames = play(
        60,
        [
            (0, OPEN),
            (300, OPEN),
            (400, SNAP_CONTACT),
            (600, SNAP_CONTACT),
            (650, SNAP_FOLLOW_THROUGH),
            (850, SNAP_FOLLOW_THROUGH),
            (900, SNAP_CONTACT),
            (980, SNAP_CONTACT),
            (1030, SNAP_FOLLOW_THROUGH),
            (1300, SNAP_FOLLOW_THROUGH),
        ],
    )
    frames = drop_frames(frames, start_ms=670, count=11)

    assert len(count_snaps(frames)) == 1


@pytest.mark.parametrize(("fps", "newcomer_from_ms"), [(60, 720), (30, 700)])
def test_other_hand_cannot_finish_a_snap_after_real_hand_vanishes(
    fps: int, newcomer_from_ms: int
) -> None:
    holding = play(fps, [(0, OPEN), (300, SNAP_CONTACT), (1000, SNAP_CONTACT)])
    newcomer = make_hand(SNAP_FOLLOW_THROUGH, LEFT_ORIGIN, side="Right")
    frames = [
        Frame(
            timestamp_ms=frame.timestamp_ms,
            hands=[] if frame.timestamp_ms < newcomer_from_ms else [newcomer],
        )
        if frame.timestamp_ms >= SNAP_RELEASE_MS
        else frame
        for frame in holding
    ]

    assert count_snaps(frames) == []


def test_two_hands_one_snaps() -> None:
    still_left_hand = make_hand(OPEN, LEFT_ORIGIN, side="Left")

    assert len(count_snaps(with_extra_hand(snap(60), still_left_hand))) == 1


@pytest.mark.parametrize("is_impostor_first", [False, True])
def test_second_hand_with_same_side_label_is_not_a_snap(is_impostor_first: bool) -> None:
    holding = play(60, [(0, OPEN), (300, SNAP_CONTACT), (1000, SNAP_CONTACT)])
    impostor = make_hand(SNAP_FOLLOW_THROUGH, LEFT_ORIGIN, side="Right")
    frames = [
        Frame(
            timestamp_ms=frame.timestamp_ms,
            hands=[impostor, *frame.hands] if is_impostor_first else [*frame.hands, impostor],
        )
        if frame.timestamp_ms >= SNAP_RELEASE_MS
        else frame
        for frame in holding
    ]

    assert count_snaps(frames) == []


def test_mislabeled_hand_cannot_fake_a_snap_while_real_hand_is_lost() -> None:
    holding = play(60, [(0, OPEN), (300, SNAP_CONTACT), (1000, SNAP_CONTACT)])
    impostor = make_hand(SNAP_FOLLOW_THROUGH, LEFT_ORIGIN, side="Right")
    frames = [
        Frame(timestamp_ms=frame.timestamp_ms, hands=[impostor])
        if frame.timestamp_ms == SNAP_RELEASE_MS
        else frame
        for frame in holding
    ]

    assert count_snaps(frames) == []


@pytest.mark.parametrize("is_still_hand_first", [False, True])
def test_snap_detected_when_both_hands_share_a_label_from_the_start(
    is_still_hand_first: bool,
) -> None:
    still_hand = make_hand(OPEN, LEFT_ORIGIN, side="Right")
    frames = [
        Frame(
            timestamp_ms=frame.timestamp_ms,
            hands=[still_hand, *frame.hands] if is_still_hand_first else [*frame.hands, still_hand],
        )
        for frame in snap(60)
    ]

    assert len(count_snaps(frames)) == 1


def test_recontact_inside_release_window_needs_a_fresh_hold() -> None:
    frames = play(
        60,
        [
            (0, OPEN),
            (300, OPEN),
            (400, SNAP_CONTACT),
            (600, SNAP_CONTACT),
            (617, SLIGHTLY_APART),
            (633, SNAP_CONTACT),
            (650, SNAP_FOLLOW_THROUGH),
            (1000, SNAP_FOLLOW_THROUGH),
        ],
    )

    assert count_snaps(frames) == []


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
