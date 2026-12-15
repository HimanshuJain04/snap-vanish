from pathlib import Path

import numpy as np

from snap_vanish.hands import LANDMARK_COUNT, Frame, Hand
from snap_vanish.recording import RecordingHeader, RecordingWriter, read_recording


def make_hand(side: str, offset: float) -> Hand:
    points = np.arange(LANDMARK_COUNT * 2, dtype=np.float64).reshape(LANDMARK_COUNT, 2) + offset
    return Hand(side=side, points=points)


def test_recording_round_trip(tmp_path: Path) -> None:
    header = RecordingHeader(label="snap", expected_snaps=2, width=1280, height=720, fps=60.0)
    frames = [
        Frame(timestamp_ms=0, hands=[]),
        Frame(timestamp_ms=17, hands=[make_hand("Right", 0.5)]),
        Frame(timestamp_ms=33, hands=[make_hand("Right", 1.25), make_hand("Left", 300.0)]),
    ]
    path = tmp_path / "session.jsonl"

    with RecordingWriter(path, header) as writer:
        for frame in frames:
            writer.write(frame)
    read_header, read_frames = read_recording(path)

    assert read_header == header
    assert [frame.timestamp_ms for frame in read_frames] == [0, 17, 33]
    for expected, actual in zip(frames, read_frames, strict=True):
        assert [hand.side for hand in actual.hands] == [hand.side for hand in expected.hands]
        for expected_hand, actual_hand in zip(expected.hands, actual.hands, strict=True):
            np.testing.assert_allclose(actual_hand.points, expected_hand.points)
