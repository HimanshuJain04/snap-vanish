import numpy as np

from snap_vanish.segment import PersonSegmenter


def test_mask_matches_frame_size_and_range() -> None:
    frame = np.zeros((720, 1280, 3), dtype=np.uint8)

    with PersonSegmenter() as segmenter:
        mask = segmenter.mask(frame, timestamp_ms=0)

    assert mask.shape == (720, 1280)
    assert mask.dtype == np.float32
    assert 0.0 <= float(mask.min()) <= float(mask.max()) <= 1.0
