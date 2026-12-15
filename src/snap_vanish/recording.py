import json
import logging
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from types import TracebackType
from typing import IO, Self, get_type_hints

import numpy as np

from snap_vanish.hands import LANDMARK_COUNT, Frame, Hand
from snap_vanish.models import PARTIAL_SUFFIX

logger = logging.getLogger(__name__)

POINT_DECIMALS = 2
POINT_SHAPE = (LANDMARK_COUNT, 2)


class RecordingFormatError(ValueError):
    pass


@dataclass(frozen=True)
class RecordingHeader:
    label: str
    expected_snaps: int
    width: int
    height: int
    fps: float

    def __post_init__(self) -> None:
        if self.expected_snaps < 0:
            raise ValueError("expected_snaps must be 0 or more")
        if self.width <= 0 or self.height <= 0:
            raise ValueError("width and height must be positive")
        if not math.isfinite(self.fps) or self.fps < 0:
            raise ValueError("fps must be a finite number, 0 when the camera does not report it")


def encode_frame(frame: Frame) -> str:
    return json.dumps(
        {
            "t": frame.timestamp_ms,
            "hands": [
                {"side": hand.side, "points": np.round(hand.points, POINT_DECIMALS).tolist()}
                for hand in frame.hands
            ],
        }
    )


def decode_header(line: str) -> RecordingHeader:
    raw = json.loads(line)
    field_types = get_type_hints(RecordingHeader)
    if not isinstance(raw, dict) or set(raw) != set(field_types):
        raise ValueError(f"header must have exactly the fields {sorted(field_types)}")
    for name, field_type in field_types.items():
        allowed = (int, float) if field_type is float else field_type
        value = raw[name]
        if isinstance(value, bool) or not isinstance(value, allowed):
            raise ValueError(f"{name} has the wrong type: {value!r}")
    return RecordingHeader(**{**raw, "fps": float(raw["fps"])})


def decode_hand(raw: dict[str, object]) -> Hand:
    points = np.array(raw["points"], dtype=np.float64)
    if points.shape != POINT_SHAPE:
        raise ValueError(f"hand has points of shape {points.shape}, expected {POINT_SHAPE}")
    return Hand(side=str(raw["side"]), points=points)


def decode_frame(line: str) -> Frame:
    raw = json.loads(line)
    return Frame(timestamp_ms=int(raw["t"]), hands=[decode_hand(hand) for hand in raw["hands"]])


class RecordingWriter:
    """JSONL recording, kept at `path` only after `mark_complete` and a clean exit."""

    def __init__(self, path: Path, header: RecordingHeader) -> None:
        if path.exists():
            raise FileExistsError(f"{path} already exists; pick a new name or delete it first")
        path.parent.mkdir(parents=True, exist_ok=True)
        self._path = path
        self._partial = path.with_name(f"{path.name}{PARTIAL_SUFFIX}")
        self._is_complete = False
        self._file: IO[str] = self._partial.open("w", encoding="utf-8")
        self._file.write(json.dumps(asdict(header)) + "\n")

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            self._file.close()
        except OSError:
            self._partial.unlink(missing_ok=True)
            raise
        if exc_type is not None or not self._is_complete:
            self._partial.unlink(missing_ok=True)
            logger.warning("discarded incomplete recording %s", self._path)
            return
        if self._path.exists():
            logger.error(
                "%s appeared during the session; recording kept at %s", self._path, self._partial
            )
            raise FileExistsError(f"{self._path} already exists")
        self._partial.rename(self._path)
        logger.info("saved recording %s", self._path)

    def write(self, frame: Frame) -> None:
        self._file.write(encode_frame(frame) + "\n")

    def mark_complete(self) -> None:
        self._is_complete = True


def read_recording(path: Path) -> tuple[RecordingHeader, list[Frame]]:
    """Raises RecordingFormatError naming `path:line` for any malformed or frameless file."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError as error:
        raise RecordingFormatError(f"{path}: not UTF-8 text: {error}") from error
    numbered_lines = [(number, line) for number, line in enumerate(lines, start=1) if line.strip()]
    if len(numbered_lines) < 2 or numbered_lines[0][0] != 1:
        raise RecordingFormatError(f"{path}: needs a header on line 1 and at least one frame")

    try:
        header = decode_header(lines[0])
    except (json.JSONDecodeError, ValueError, OverflowError) as error:
        raise RecordingFormatError(f"{path}:1: bad header: {error}") from error

    frames = []
    for line_number, line in numbered_lines[1:]:
        try:
            frames.append(decode_frame(line))
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            raise RecordingFormatError(f"{path}:{line_number}: bad frame: {error}") from error
    return header, frames
