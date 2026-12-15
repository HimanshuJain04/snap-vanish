import cv2
import mediapipe as mp
import numpy as np
from numpy.typing import NDArray

from snap_vanish.camera import Image
from snap_vanish.hands import Hand
from snap_vanish.snap import MIDDLE_TIP, THUMB_TIP

BONE_COLOR = (255, 255, 255)
JOINT_COLOR = (0, 200, 255)
SNAP_FINGER_COLOR = (0, 0, 255)
TEXT_COLOR = (255, 255, 255)
TEXT_SHADOW_COLOR = (0, 0, 0)
SNAP_TEXT_COLOR = (0, 255, 255)

BONE_THICKNESS = 2
JOINT_RADIUS = 4
SNAP_FINGER_RADIUS = 8
FILLED = -1
SHADOW_EXTRA_THICKNESS = 3
STATUS_THICKNESS = 2

FONT = cv2.FONT_HERSHEY_SIMPLEX
STATUS_SCALE = 0.7
STATUS_LINE_HEIGHT = 28
STATUS_MARGIN = 16
SNAP_TEXT = "SNAP"
SNAP_SCALE = 4.0
SNAP_THICKNESS = 10

HAND_CONNECTIONS = [
    (connection.start, connection.end)
    for connection in mp.tasks.vision.HandLandmarksConnections.HAND_CONNECTIONS
]


def to_pixel(point: NDArray[np.float64]) -> tuple[int, int]:
    return int(point[0]), int(point[1])


def draw_hands(image: Image, hands: list[Hand]) -> None:
    for hand in hands:
        for start, end in HAND_CONNECTIONS:
            cv2.line(
                image,
                to_pixel(hand.points[start]),
                to_pixel(hand.points[end]),
                BONE_COLOR,
                BONE_THICKNESS,
            )
        for point in hand.points:
            cv2.circle(image, to_pixel(point), JOINT_RADIUS, JOINT_COLOR, FILLED)
        for tip in (THUMB_TIP, MIDDLE_TIP):
            cv2.circle(
                image, to_pixel(hand.points[tip]), SNAP_FINGER_RADIUS, SNAP_FINGER_COLOR, FILLED
            )


def draw_text(
    image: Image, text: str, origin: tuple[int, int], scale: float, thickness: int
) -> None:
    cv2.putText(
        image,
        text,
        origin,
        FONT,
        scale,
        TEXT_SHADOW_COLOR,
        thickness + SHADOW_EXTRA_THICKNESS,
        cv2.LINE_AA,
    )
    cv2.putText(image, text, origin, FONT, scale, TEXT_COLOR, thickness, cv2.LINE_AA)


def draw_status(image: Image, lines: list[str]) -> None:
    for index, line in enumerate(lines):
        origin = (STATUS_MARGIN, STATUS_MARGIN + STATUS_LINE_HEIGHT * (index + 1))
        draw_text(image, line, origin, STATUS_SCALE, STATUS_THICKNESS)


def draw_snap_flash(image: Image) -> None:
    (text_width, text_height), _ = cv2.getTextSize(SNAP_TEXT, FONT, SNAP_SCALE, SNAP_THICKNESS)
    height, width = image.shape[:2]
    origin = ((width - text_width) // 2, (height + text_height) // 2)
    cv2.putText(
        image,
        SNAP_TEXT,
        origin,
        FONT,
        SNAP_SCALE,
        TEXT_SHADOW_COLOR,
        SNAP_THICKNESS * 2,
        cv2.LINE_AA,
    )
    cv2.putText(
        image, SNAP_TEXT, origin, FONT, SNAP_SCALE, SNAP_TEXT_COLOR, SNAP_THICKNESS, cv2.LINE_AA
    )
