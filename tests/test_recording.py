import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pytest

from snap_vanish.hands import LANDMARK_COUNT, Frame, Hand
from snap_vanish.recording import (
    RecordingFormatError,
    RecordingHeader,
    RecordingWriter,
    read_recording,
)

HEADER = RecordingHeader(label="snap", expected_snaps=2, width=1280, height=720, fps=60.0)


def make_hand(side: str, offset: float) -> Hand:
    points = np.arange(LANDMARK_COUNT * 2, dtype=np.float64).reshape(LANDMARK_COUNT, 2) + offset
    return Hand(side=side, points=points)


def write_lines(path: Path, lines: list[str]) -> Path:
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
    return path


def test_recording_round_trip(tmp_path: Path) -> None:
    frames = [
        Frame(timestamp_ms=0, hands=[]),
        Frame(timestamp_ms=17, hands=[make_hand("Right", 0.5)]),
        Frame(timestamp_ms=33, hands=[make_hand("Right", 1.25), make_hand("Left", 300.0)]),
    ]
    path = tmp_path / "session.jsonl"

    with RecordingWriter(path, HEADER) as writer:
        for frame in frames:
            writer.write(frame)
        writer.mark_complete()
    read_header, read_frames = read_recording(path)

    assert read_header == HEADER
    assert [frame.timestamp_ms for frame in read_frames] == [0, 17, 33]
    for expected, actual in zip(frames, read_frames, strict=True):
        assert [hand.side for hand in actual.hands] == [hand.side for hand in expected.hands]
        for expected_hand, actual_hand in zip(expected.hands, actual.hands, strict=True):
            np.testing.assert_allclose(actual_hand.points, expected_hand.points)


def test_incomplete_recording_is_discarded(tmp_path: Path) -> None:
    path = tmp_path / "session.jsonl"

    with RecordingWriter(path, HEADER) as writer:
        writer.write(Frame(timestamp_ms=0, hands=[make_hand("Right", 0.0)]))

    assert list(tmp_path.iterdir()) == []


def test_recording_discarded_when_session_raises(tmp_path: Path) -> None:
    path = tmp_path / "session.jsonl"

    with pytest.raises(KeyboardInterrupt), RecordingWriter(path, HEADER) as writer:
        writer.mark_complete()
        raise KeyboardInterrupt

    assert list(tmp_path.iterdir()) == []


def test_recording_refuses_to_overwrite(tmp_path: Path) -> None:
    path = write_lines(tmp_path / "session.jsonl", ["keep me"])

    with pytest.raises(FileExistsError):
        RecordingWriter(path, HEADER)

    assert path.read_text(encoding="utf-8") == "keep me\n"


def test_malformed_frame_names_file_and_line(tmp_path: Path) -> None:
    header_line = json.dumps(asdict(HEADER))
    path = write_lines(tmp_path / "bad.jsonl", [header_line, '{"t": 0, "hands": []}', '{"t": 1'])

    with pytest.raises(RecordingFormatError, match=r"bad\.jsonl:3"):
        read_recording(path)


def test_wrong_point_count_is_rejected(tmp_path: Path) -> None:
    header_line = json.dumps(asdict(HEADER))
    frame_line = json.dumps({"t": 0, "hands": [{"side": "Right", "points": [[0, 0]] * 5}]})
    path = write_lines(tmp_path / "short.jsonl", [header_line, frame_line])

    with pytest.raises(RecordingFormatError, match=r"short\.jsonl:2"):
        read_recording(path)


@pytest.mark.parametrize("lines", [[], [json.dumps(asdict(HEADER))]], ids=["empty", "no-frames"])
def test_recording_without_frames_is_rejected(tmp_path: Path, lines: list[str]) -> None:
    path = write_lines(tmp_path / "empty.jsonl", lines)

    with pytest.raises(RecordingFormatError, match=r"empty\.jsonl"):
        read_recording(path)


def test_blank_lines_are_ignored(tmp_path: Path) -> None:
    header_line = json.dumps(asdict(HEADER))
    path = write_lines(tmp_path / "gaps.jsonl", [header_line, "", '{"t": 0, "hands": []}', ""])

    _, frames = read_recording(path)

    assert [frame.timestamp_ms for frame in frames] == [0]


def test_non_utf8_file_is_a_format_error(tmp_path: Path) -> None:
    path = tmp_path / "binary.jsonl"
    path.write_bytes(b"\xff\xfe\x00")

    with pytest.raises(RecordingFormatError, match=r"binary\.jsonl"):
        read_recording(path)


@pytest.mark.parametrize(
    "bad_field",
    [
        {"expected_snaps": "10"},
        {"expected_snaps": -1},
        {"width": True},
        {"fps": "60"},
        {"width": 0},
        {"fps": float("nan")},
        {"fps": 10**400},
    ],
    ids=[
        "count-as-text",
        "negative-count",
        "bool-width",
        "fps-as-text",
        "zero-width",
        "nan-fps",
        "huge-fps",
    ],
)
def test_header_with_wrong_field_types_is_rejected(
    tmp_path: Path, bad_field: dict[str, object]
) -> None:
    header_line = json.dumps({**asdict(HEADER), **bad_field})
    path = write_lines(tmp_path / "header.jsonl", [header_line, '{"t": 0, "hands": []}'])

    with pytest.raises(RecordingFormatError, match=r"header\.jsonl:1"):
        read_recording(path)


def test_unknown_camera_fps_is_recorded_as_zero(tmp_path: Path) -> None:
    path = tmp_path / "session.jsonl"
    header = RecordingHeader(label="snap", expected_snaps=0, width=1280, height=720, fps=0.0)

    with RecordingWriter(path, header) as writer:
        writer.write(Frame(timestamp_ms=0, hands=[]))
        writer.mark_complete()

    assert read_recording(path)[0] == header


def test_invalid_header_is_rejected_before_recording_starts(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="width"):
        RecordingHeader(label="snap", expected_snaps=0, width=0, height=720, fps=60.0)


def test_file_created_during_session_is_not_overwritten(tmp_path: Path) -> None:
    path = tmp_path / "session.jsonl"

    with pytest.raises(FileExistsError), RecordingWriter(path, HEADER) as writer:
        writer.mark_complete()
        path.write_text("someone else's file", encoding="utf-8")

    assert path.read_text(encoding="utf-8") == "someone else's file"
    assert (tmp_path / "session.jsonl.part").exists()
