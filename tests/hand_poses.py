from collections.abc import Callable

import numpy as np

from snap_vanish.hands import Frame, Hand
from snap_vanish.snap import MIDDLE_TIP, MILLISECONDS_PER_SECOND, THUMB_TIP

INDEX_TIP = 8
SNAP_CONTACT_MS = 400
SNAP_RELEASE_MS = 600

RIGHT_ORIGIN = (640.0, 500.0)
LEFT_ORIGIN = (300.0, 500.0)

OPEN_HAND = np.array(
    [
        (0, 0),
        (-30, -20),
        (-50, -45),
        (-65, -70),
        (-75, -95),
        (-25, -95),
        (-28, -135),
        (-30, -160),
        (-32, -180),
        (0, -100),
        (0, -145),
        (0, -175),
        (0, -200),
        (22, -95),
        (25, -135),
        (27, -160),
        (28, -180),
        (42, -85),
        (48, -110),
        (52, -130),
        (55, -150),
    ],
    dtype=np.float64,
)

Pose = dict[int, tuple[float, float]]
Keyframes = list[tuple[int, Pose]]

OPEN: Pose = {}
SNAP_CONTACT: Pose = {THUMB_TIP: (-35, -110), MIDDLE_TIP: (-40, -115)}
SNAP_FOLLOW_THROUGH: Pose = {THUMB_TIP: (-90, -120), MIDDLE_TIP: (-20, -40)}


def make_hand(pose: Pose, origin: tuple[float, float] = RIGHT_ORIGIN, side: str = "Right") -> Hand:
    points = OPEN_HAND.copy()
    for index, point in pose.items():
        points[index] = point
    return Hand(side=side, points=points + np.array(origin))


def blend(start: Pose, end: Pose, fraction: float) -> Pose:
    blended: Pose = {}
    for index in start.keys() | end.keys():
        first = np.array(start.get(index, OPEN_HAND[index]))
        second = np.array(end.get(index, OPEN_HAND[index]))
        mixed = first + (second - first) * fraction
        blended[index] = (float(mixed[0]), float(mixed[1]))
    return blended


def pose_at(keyframes: Keyframes, time_ms: float) -> Pose:
    for (start_ms, start_pose), (end_ms, end_pose) in zip(keyframes, keyframes[1:], strict=False):
        if start_ms <= time_ms <= end_ms:
            return blend(start_pose, end_pose, (time_ms - start_ms) / (end_ms - start_ms))
    return keyframes[-1][1]


def frame_times(fps: int, duration_ms: int) -> list[int]:
    return [round(index * 1000 / fps) for index in range(int(duration_ms * fps / 1000) + 1)]


def play(
    fps: int,
    keyframes: Keyframes,
    origin: tuple[float, float] = RIGHT_ORIGIN,
    side: str = "Right",
) -> list[Frame]:
    return [
        Frame(timestamp_ms=time_ms, hands=[make_hand(pose_at(keyframes, time_ms), origin, side)])
        for time_ms in frame_times(fps, keyframes[-1][0])
    ]


def moving(fps: int, duration_ms: int, hand_at: Callable[[float], Hand]) -> list[Frame]:
    return [
        Frame(timestamp_ms=time_ms, hands=[hand_at(time_ms / 1000)])
        for time_ms in frame_times(fps, duration_ms)
    ]


def snap_keyframes(
    contact_ms: int = SNAP_CONTACT_MS, release_ms: int = SNAP_RELEASE_MS
) -> Keyframes:
    return [
        (0, OPEN),
        (contact_ms - 100, OPEN),
        (contact_ms, SNAP_CONTACT),
        (release_ms, SNAP_CONTACT),
        (release_ms + 50, SNAP_FOLLOW_THROUGH),
        (release_ms + 400, SNAP_FOLLOW_THROUGH),
    ]


def snap(fps: int, origin: tuple[float, float] = RIGHT_ORIGIN, side: str = "Right") -> list[Frame]:
    return play(fps, snap_keyframes(), origin, side)


def slow_release(fps: int) -> list[Frame]:
    return play(
        fps,
        [(0, OPEN), (300, SNAP_CONTACT), (600, SNAP_CONTACT), (1200, SNAP_FOLLOW_THROUGH)],
    )


def brief_touch(fps: int) -> list[Frame]:
    return play(
        fps,
        [(0, OPEN), (383, OPEN), (400, SNAP_CONTACT), (417, SNAP_FOLLOW_THROUGH), (800, OPEN)],
    )


def release_without_middle_drop(fps: int) -> list[Frame]:
    thumb_away: Pose = {THUMB_TIP: (-90, -200), MIDDLE_TIP: SNAP_CONTACT[MIDDLE_TIP]}
    return play(
        fps,
        [
            (0, OPEN),
            (300, SNAP_CONTACT),
            (600, SNAP_CONTACT),
            (650, thumb_away),
            (1000, thumb_away),
        ],
    )


def pinch_index(fps: int) -> list[Frame]:
    pinch: Pose = {THUMB_TIP: (-30, -130), INDEX_TIP: (-30, -130)}
    return play(fps, [(0, OPEN), (300, pinch), (700, pinch), (740, OPEN), (1000, OPEN)])


def wave(fps: int) -> list[Frame]:
    def hand_at(seconds: float) -> Hand:
        shift = 150 * np.sin(2 * np.pi * 2 * seconds)
        return make_hand(OPEN, (RIGHT_ORIGIN[0] + shift, RIGHT_ORIGIN[1]))

    return moving(fps, 1500, hand_at)


def thumbs_up(fps: int) -> list[Frame]:
    curled: Pose = {INDEX_TIP: (-20, -60), MIDDLE_TIP: (-10, -60), THUMB_TIP: (-40, -170)}
    return play(fps, [(0, OPEN), (300, curled), (1200, curled)])


def point_then_open(fps: int) -> list[Frame]:
    pointing: Pose = {MIDDLE_TIP: (-5, -70), THUMB_TIP: (-25, -80)}
    return play(fps, [(0, pointing), (800, pointing), (840, OPEN), (1200, OPEN)])


def face_scratch(fps: int) -> list[Frame]:
    def hand_at(seconds: float) -> Hand:
        curl = 40 + 40 * np.sin(2 * np.pi * 4 * seconds)
        return make_hand({MIDDLE_TIP: (0, -200 + curl), INDEX_TIP: (-32, -180 + curl)})

    return moving(fps, 1500, hand_at)


def drop_frames(frames: list[Frame], start_ms: int, count: int) -> list[Frame]:
    first = next(index for index, frame in enumerate(frames) if frame.timestamp_ms > start_ms)
    return [
        Frame(timestamp_ms=frame.timestamp_ms, hands=[])
        if first <= index < first + count
        else frame
        for index, frame in enumerate(frames)
    ]


def with_extra_hand(frames: list[Frame], hand: Hand, from_ms: int = 0) -> list[Frame]:
    return [
        Frame(timestamp_ms=frame.timestamp_ms, hands=[*frame.hands, hand])
        if frame.timestamp_ms >= from_ms
        else frame
        for frame in frames
    ]


def drifting(frames: list[Frame], pixels_per_second: float) -> list[Frame]:
    return [
        Frame(
            timestamp_ms=frame.timestamp_ms,
            hands=[
                Hand(
                    side=hand.side,
                    points=hand.points
                    + np.array(
                        [pixels_per_second * frame.timestamp_ms / MILLISECONDS_PER_SECOND, 0.0]
                    ),
                )
                for hand in frame.hands
            ],
        )
        for frame in frames
    ]
