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
    cooldown_ms: int = 500


@dataclass(frozen=True)
class HandMeasure:
    """`gap`: thumb tip to middle tip. `palm_distance`: middle tip to the thumb-base palm area."""

    gap: float
    palm_distance: float


def measure(hand: Hand) -> HandMeasure:
    points = hand.points
    hand_size = float(np.linalg.norm(points[WRIST] - points[MIDDLE_MCP]))
    palm = points[[WRIST, THUMB_CMC, THUMB_MCP]].mean(axis=0)
    return HandMeasure(
        gap=float(np.linalg.norm(points[THUMB_TIP] - points[MIDDLE_TIP])) / hand_size,
        palm_distance=float(np.linalg.norm(points[MIDDLE_TIP] - palm)) / hand_size,
    )


class Phase(Enum):
    IDLE = "idle"
    TOUCHING = "touching"
    RELEASED = "released"


@dataclass
class HandState:
    phase: Phase = Phase.IDLE
    contact_start_ms: int = 0
    last_contact_ms: int = 0
    palm_distance_at_contact: float = 0.0
    release_start_ms: int = 0
    last_seen_ms: int = 0
    cooldown_until_ms: int = 0
    last_wrist: Points | None = None

    def start_contact(self, timestamp_ms: int, palm_distance: float) -> None:
        self.phase = Phase.TOUCHING
        self.contact_start_ms = timestamp_ms
        self.keep_contact(timestamp_ms, palm_distance)

    def keep_contact(self, timestamp_ms: int, palm_distance: float) -> None:
        self.last_contact_ms = timestamp_ms
        self.palm_distance_at_contact = palm_distance


@dataclass
class SnapDetector:
    """Feeds on frames in timestamp order; `update` returns True on the frame a snap completes."""

    thresholds: SnapThresholds = field(default_factory=SnapThresholds)
    states: dict[str, HandState] = field(default_factory=dict)

    @property
    def phase_by_side(self) -> dict[str, str]:
        return {side: state.phase.value for side, state in self.states.items()}

    def update(self, frame: Frame) -> bool:
        """When two hands share a side label, only the one nearest that side's last wrist counts."""
        self._forget_missing_hands(frame)
        is_snap = False
        for hand in self._one_hand_per_side(frame.hands):
            state = self.states.setdefault(hand.side, HandState())
            state.last_seen_ms = frame.timestamp_ms
            state.last_wrist = hand.points[WRIST]
            if self._step(state, measure(hand), frame.timestamp_ms):
                is_snap = True
        return is_snap

    def _one_hand_per_side(self, hands: list[Hand]) -> list[Hand]:
        chosen: dict[str, Hand] = {}
        for hand in hands:
            current = chosen.get(hand.side)
            if current is None or self._wrist_jump(hand) < self._wrist_jump(current):
                chosen[hand.side] = hand
        return list(chosen.values())

    def _wrist_jump(self, hand: Hand) -> float:
        state = self.states.get(hand.side)
        if state is None or state.last_wrist is None:
            return 0.0
        return float(np.linalg.norm(hand.points[WRIST] - state.last_wrist))

    def _forget_missing_hands(self, frame: Frame) -> None:
        for state in self.states.values():
            if frame.timestamp_ms - state.last_seen_ms > self.thresholds.max_missing_ms:
                state.phase = Phase.IDLE

    def _step(self, state: HandState, hand: HandMeasure, timestamp_ms: int) -> bool:
        limits = self.thresholds
        is_touching = hand.gap < limits.contact_gap

        if timestamp_ms < state.cooldown_until_ms:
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
        state.cooldown_until_ms = timestamp_ms + limits.cooldown_ms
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
