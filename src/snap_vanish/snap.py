from dataclasses import dataclass, field
from enum import Enum

import numpy as np

from snap_vanish.hands import Frame, Hand, Points

WRIST = 0
THUMB_CMC = 1
THUMB_MCP = 2
THUMB_TIP = 4
MIDDLE_MCP = 9
MIDDLE_TIP = 12

MILLISECONDS_PER_SECOND = 1000


@dataclass(frozen=True)
class SnapThresholds:
    """Distances are in hand sizes (wrist to middle knuckle); times in milliseconds."""

    contact_gap: float = 0.30
    min_contact_ms: int = 50
    apart_gap: float = 0.90
    middle_drop: float = 0.45
    min_drop_speed: float = 4.0
    release_window_ms: int = 250
    max_missing_ms: int = 150
    max_wrist_jump: float = 1.0
    max_wrist_speed: float = 20.0
    cooldown_ms: int = 500


@dataclass(frozen=True)
class HandMeasure:
    """`gap`: thumb tip to middle tip. `palm_distance`: middle tip to the thumb-base palm area."""

    gap: float
    palm_distance: float


def hand_size(hand: Hand) -> float:
    return float(np.linalg.norm(hand.points[WRIST] - hand.points[MIDDLE_MCP]))


def measure(hand: Hand) -> HandMeasure:
    points = hand.points
    size = hand_size(hand)
    palm = points[[WRIST, THUMB_CMC, THUMB_MCP]].mean(axis=0)
    return HandMeasure(
        gap=float(np.linalg.norm(points[THUMB_TIP] - points[MIDDLE_TIP])) / size,
        palm_distance=float(np.linalg.norm(points[MIDDLE_TIP] - palm)) / size,
    )


class Phase(Enum):
    IDLE = "idle"
    TOUCHING = "touching"
    RELEASED = "released"


@dataclass
class HandState:
    wrist: Points
    last_seen_ms: int
    phase: Phase = Phase.IDLE
    contact_start_ms: int = 0
    last_contact_ms: int = 0
    palm_distance_at_contact: float = 0.0
    release_start_ms: int = 0

    def start_contact(self, timestamp_ms: int, palm_distance: float) -> None:
        self.phase = Phase.TOUCHING
        self.contact_start_ms = timestamp_ms
        self.keep_contact(timestamp_ms, palm_distance)

    def keep_contact(self, timestamp_ms: int, palm_distance: float) -> None:
        self.last_contact_ms = timestamp_ms
        self.palm_distance_at_contact = palm_distance


@dataclass
class SnapDetector:
    """Frames in timestamp order; `update` is True on a snap. Tracks hands by wrist, not label."""

    thresholds: SnapThresholds = field(default_factory=SnapThresholds)
    tracks: list[HandState] = field(default_factory=list, init=False)
    phase_by_hand: list[str] = field(default_factory=list, init=False)
    cooldown_until_ms: int = field(default=0, init=False)

    def update(self, frame: Frame) -> bool:
        self.tracks = [
            track
            for track in self.tracks
            if frame.timestamp_ms - track.last_seen_ms <= self.thresholds.max_missing_ms
        ]
        matched_tracks = self._match_tracks(frame)
        is_snap = False
        for hand, track in zip(frame.hands, matched_tracks, strict=True):
            track.wrist = hand.points[WRIST]
            track.last_seen_ms = frame.timestamp_ms
            if self._step(track, measure(hand), frame.timestamp_ms):
                is_snap = True
        if is_snap:
            self.cooldown_until_ms = frame.timestamp_ms + self.thresholds.cooldown_ms
        self.phase_by_hand = [track.phase.value for track in matched_tracks]
        return is_snap

    def _match_tracks(self, frame: Frame) -> list[HandState]:
        candidates = sorted(
            (wrist_jump, hand_index, track_index)
            for hand_index, hand in enumerate(frame.hands)
            for track_index, track in enumerate(self.tracks)
            if (wrist_jump := self._wrist_jump(hand, track))
            <= self._allowed_wrist_jump(track, frame.timestamp_ms)
        )
        matched: dict[int, HandState] = {}
        used_track_indexes: set[int] = set()
        for _, hand_index, track_index in candidates:
            if hand_index in matched or track_index in used_track_indexes:
                continue
            matched[hand_index] = self.tracks[track_index]
            used_track_indexes.add(track_index)
        for hand_index, hand in enumerate(frame.hands):
            if hand_index not in matched:
                new_track = HandState(wrist=hand.points[WRIST], last_seen_ms=frame.timestamp_ms)
                self.tracks.append(new_track)
                matched[hand_index] = new_track
        return [matched[hand_index] for hand_index in range(len(frame.hands))]

    @staticmethod
    def _wrist_jump(hand: Hand, track: HandState) -> float:
        return float(np.linalg.norm(hand.points[WRIST] - track.wrist)) / hand_size(hand)

    def _allowed_wrist_jump(self, track: HandState, timestamp_ms: int) -> float:
        seconds_missing = (timestamp_ms - track.last_seen_ms) / MILLISECONDS_PER_SECOND
        return self.thresholds.max_wrist_jump + self.thresholds.max_wrist_speed * seconds_missing

    def _step(self, state: HandState, hand: HandMeasure, timestamp_ms: int) -> bool:
        limits = self.thresholds
        is_touching = hand.gap < limits.contact_gap

        if timestamp_ms < self.cooldown_until_ms:
            state.phase = Phase.IDLE
            return False

        if state.phase is Phase.IDLE:
            if is_touching:
                state.start_contact(timestamp_ms, hand.palm_distance)
            return False

        if state.phase is Phase.TOUCHING:
            if is_touching:
                state.keep_contact(timestamp_ms, hand.palm_distance)
                return False
            if state.last_contact_ms - state.contact_start_ms < limits.min_contact_ms:
                state.phase = Phase.IDLE
                return False
            state.phase = Phase.RELEASED
            state.release_start_ms = timestamp_ms

        if timestamp_ms - state.release_start_ms > limits.release_window_ms:
            state.phase = Phase.IDLE
            if is_touching:
                state.start_contact(timestamp_ms, hand.palm_distance)
            return False

        if is_touching:
            state.start_contact(timestamp_ms, hand.palm_distance)
            return False

        if not self._is_flick(state, hand, timestamp_ms):
            return False

        state.phase = Phase.IDLE
        return True

    def _is_flick(self, state: HandState, hand: HandMeasure, timestamp_ms: int) -> bool:
        if timestamp_ms <= state.last_contact_ms:
            return False
        limits = self.thresholds
        drop = state.palm_distance_at_contact - hand.palm_distance
        elapsed_seconds = (timestamp_ms - state.last_contact_ms) / MILLISECONDS_PER_SECOND
        return (
            hand.gap >= limits.apart_gap
            and drop >= limits.middle_drop
            and drop / elapsed_seconds >= limits.min_drop_speed
        )


def count_snaps(frames: list[Frame], thresholds: SnapThresholds | None = None) -> list[int]:
    """Timestamps (ms) of every snap a fresh detector finds in `frames`."""
    detector = SnapDetector(thresholds or SnapThresholds())
    return [frame.timestamp_ms for frame in frames if detector.update(frame)]
