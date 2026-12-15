import json
from dataclasses import asdict, dataclass
from pathlib import Path
from types import TracebackType
from typing import IO, Self

import numpy as np

from snap_vanish.hands import Frame, Hand

POINT_DECIMALS = 2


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


def decode_frame(line: str) -> Frame:
    raw = json.loads(line)
    return Frame(
        timestamp_ms=int(raw["t"]),
        hands=[
            Hand(side=str(hand["side"]), points=np.array(hand["points"], dtype=np.float64))
            for hand in raw["hands"]
        ],
    )


class RecordingWriter:
    """Writes a JSONL landmark recording: header object on line 1, then one frame per line."""

    def __init__(self, path: Path, header: RecordingHeader) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._file: IO[str] = path.open("w", encoding="utf-8")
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

    def write(self, frame: Frame) -> None:
        self._file.write(encode_frame(frame) + "\n")


def read_recording(path: Path) -> tuple[RecordingHeader, list[Frame]]:
    header_line, *frame_lines = path.read_text(encoding="utf-8").splitlines()
    header = RecordingHeader(**json.loads(header_line))
    return header, [decode_frame(line) for line in frame_lines if line.strip()]
