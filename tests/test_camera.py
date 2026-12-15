import numpy as np
import pytest

from snap_vanish import camera
from snap_vanish.camera import MAX_CONSECUTIVE_READ_FAILURES, read_frame

BLACK_FRAME = np.zeros((2, 2, 3), dtype=np.uint8)


class FlakyCamera:
    def __init__(self, failures_before_frame: int) -> None:
        self.failures_left = failures_before_frame

    def read(self) -> tuple[bool, np.ndarray | None]:
        if self.failures_left > 0:
            self.failures_left -= 1
            return False, None
        return True, BLACK_FRAME


@pytest.fixture(autouse=True)
def no_retry_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(camera, "READ_RETRY_DELAY_SECONDS", 0.0)


def test_read_frame_recovers_from_a_few_dropped_reads() -> None:
    frame = read_frame(FlakyCamera(failures_before_frame=MAX_CONSECUTIVE_READ_FAILURES - 1))

    assert frame is not None


def test_read_frame_gives_up_after_too_many_dropped_reads() -> None:
    assert read_frame(FlakyCamera(failures_before_frame=MAX_CONSECUTIVE_READ_FAILURES)) is None
