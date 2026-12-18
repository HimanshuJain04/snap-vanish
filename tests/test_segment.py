import mediapipe as mp
import numpy as np
import pytest

from snap_vanish import segment
from snap_vanish.segment import PersonSegmenter, smooth


def test_smooth_returns_current_on_the_first_frame() -> None:
    current = np.full((4, 4), 0.8, dtype=np.float32)

    assert smooth(None, current) is current


def test_smooth_resets_when_the_frame_size_changes() -> None:
    previous = np.zeros((4, 4), dtype=np.float32)
    current = np.ones((2, 2), dtype=np.float32)

    assert smooth(previous, current) is current


def test_smooth_blends_previous_and_current() -> None:
    previous = np.ones((2, 2), dtype=np.float32)
    current = np.zeros((2, 2), dtype=np.float32)

    blended = smooth(previous, current, weight=0.5)

    assert blended.dtype == np.float32
    np.testing.assert_allclose(blended, 0.5)


def test_smooth_attenuates_a_single_frame_spike() -> None:
    steady = np.zeros((2, 2), dtype=np.float32)
    spike = np.ones((2, 2), dtype=np.float32)

    attenuated = smooth(steady, spike, weight=0.5)

    assert float(attenuated.max()) < 1.0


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
