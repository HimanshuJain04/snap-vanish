import mediapipe as mp
import numpy as np
import pytest

from snap_vanish import segment
from snap_vanish.segment import PersonSegmenter


def test_mask_matches_frame_size_and_range() -> None:
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)

    with PersonSegmenter() as segmenter:
        mask = segmenter.mask(frame, timestamp_ms=0)

    assert mask.shape == (720, 1280)
    assert mask.dtype == np.float32
    assert 0.0 <= float(mask.min()) <= float(mask.max()) <= 1.0


def test_segmenter_runs_on_the_cpu(monkeypatch: pytest.MonkeyPatch) -> None:
    delegates: list[object] = []
    real_create = segment.create_segmenter

    def record(delegate: object) -> object:
        delegates.append(delegate)
        return real_create(delegate)

    monkeypatch.setattr(segment, "create_segmenter", record)

    with segment.PersonSegmenter():
        pass

    assert delegates == [mp.tasks.BaseOptions.Delegate.CPU]
