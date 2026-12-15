import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from types import TracebackType
from typing import IO, Self

import numpy as np

from snap_vanish.hands import LANDMARK_COUNT, Frame, Hand

logger = logging.getLogger(__name__)

POINT_DECIMALS = 2
POINT_SHAPE = (LANDMARK_COUNT, 2)
PARTIAL_SUFFIX = ".part"


class RecordingFormatError(ValueError):
    pass


@dataclass(frozen=True)
class RecordingHeader:
    label: str
    expected_snaps: int
    width: int
    height: int
    fps: float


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
        self._file.close()
        if exc_type is None and self._is_complete:
            self._partial.rename(self._path)
            logger.info("saved recording %s", self._path)
            return
        self._partial.unlink()
        logger.warning("discarded incomplete recording %s", self._path)

    def write(self, frame: Frame) -> None:
        self._file.write(encode_frame(frame) + "\n")

    def mark_complete(self) -> None:
        self._is_complete = True


def read_recording(path: Path) -> tuple[RecordingHeader, list[Frame]]:
    """Raises RecordingFormatError naming `path:line` for any malformed or frameless file."""
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) < 2:
        raise RecordingFormatError(f"{path}: needs a header line and at least one frame")

    try:
        header = RecordingHeader(**json.loads(lines[0]))
    except (json.JSONDecodeError, TypeError) as error:
        raise RecordingFormatError(f"{path}:1: bad header: {error}") from error

    frames = []
    for line_number, line in enumerate(lines[1:], start=2):
        try:
            frames.append(decode_frame(line))
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            raise RecordingFormatError(f"{path}:{line_number}: bad frame: {error}") from error
    return header, frames
