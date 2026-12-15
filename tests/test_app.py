from pathlib import Path

import numpy as np
import pytest
from hand_poses import OPEN, make_hand

from snap_vanish import app
from snap_vanish.app import LiveState, Pipeline, render_frames
from snap_vanish.camera import Image
from snap_vanish.hands import Hand
from snap_vanish.segment import Mask
from snap_vanish.session import EXIT_SETUP_FAILED, EXIT_VIRTUAL_CAMERA_LOST, mirror

WIDTH = 1280
HEIGHT = 720


class StillTracker:
    def track(self, frame_bgr: Image, timestamp_ms: int) -> list[Hand]:
        return [make_hand(OPEN)]


class LeftHalfSegmenter:
    def mask(self, frame_bgr: Image, timestamp_ms: int) -> Mask:
        mask = np.zeros(frame_bgr.shape[:2], dtype=np.float32)
        mask[:, : frame_bgr.shape[1] // 2] = 1.0
        return mask


def make_pipeline() -> Pipeline:
    background = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    return Pipeline(
        tracker=StillTracker(),
        segmenter=LeftHalfSegmenter(),
        background=background,
        virtual_camera=None,
    )


def camera_image() -> Image:
    image = np.full((HEIGHT, WIDTH, 3), 200, dtype=np.uint8)
    image[:, : WIDTH // 4] = (10, 20, 30)
    return image


def test_virtual_camera_frame_is_unmirrored_and_has_no_overlay() -> None:
    with_overlay, _ = render_frames(camera_image(), 0, make_pipeline(), LiveState())
    without_overlay, _ = render_frames(
        camera_image(), 0, make_pipeline(), LiveState(is_overlay_visible=False)
    )

    np.testing.assert_array_equal(with_overlay, without_overlay)
    assert tuple(with_overlay[HEIGHT // 2, 0]) == (10, 20, 30)
    assert tuple(with_overlay[HEIGHT // 2, WIDTH - 1]) == (0, 0, 0)


def test_preview_is_mirrored_output_with_overlay() -> None:
    output, preview = render_frames(camera_image(), 0, make_pipeline(), LiveState())

    assert tuple(preview[HEIGHT // 2, WIDTH - 1]) == (10, 20, 30)
    assert not np.array_equal(preview, mirror(output))


def test_preview_without_overlay_is_plain_mirror() -> None:
    output, preview = render_frames(
        camera_image(), 0, make_pipeline(), LiveState(is_overlay_visible=False)
    )

    np.testing.assert_array_equal(preview, mirror(output))


def test_virtual_camera_failure_mid_session_exits_with_its_own_code() -> None:
    class BrokenVirtualCamera:
        device = "OBS Virtual Camera"

        def send(self, frame: Image) -> None:
            raise RuntimeError("extension went away")

        def close(self) -> None:
            pass

    pipeline = make_pipeline()
    pipeline.virtual_camera = BrokenVirtualCamera()

    assert app.send_to_virtual_camera(pipeline, camera_image()) == EXIT_VIRTUAL_CAMERA_LOST


def test_missing_obs_exits_as_setup_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise RuntimeError("'obs' backend: OBS Virtual Camera is not installed")

    monkeypatch.setattr(app, "load_background", lambda *args: np.zeros((1, 1, 3), np.uint8))
    monkeypatch.setattr("snap_vanish.virtual_camera.pyvirtualcam.Camera", fail)
    monkeypatch.setattr(app, "HandTracker", lambda: _NullContext())
    monkeypatch.setattr(app, "PersonSegmenter", lambda: _NullContext())
    monkeypatch.setattr(app, "open_camera", lambda index: _FakeCapture())

    assert app.main(["--background", str(Path("unused.png"))]) == EXIT_SETUP_FAILED


def test_virtual_camera_that_fails_to_close_still_exits_with_its_own_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class VanishedVirtualCamera:
        device = "OBS Virtual Camera"

        def send(self, frame: Image) -> None:
            raise RuntimeError("extension went away")

        def close(self) -> None:
            raise RuntimeError("extension went away")

    monkeypatch.setattr(app, "load_background", lambda *args: np.zeros((1, 1, 3), np.uint8))
    monkeypatch.setattr(app, "HandTracker", lambda: _NullContext())
    monkeypatch.setattr(app, "PersonSegmenter", lambda: _NullContext())
    monkeypatch.setattr(app, "open_camera", lambda index: _FakeCapture())
    monkeypatch.setattr(app, "open_virtual_camera", lambda *args: VanishedVirtualCamera())
    monkeypatch.setattr(app, "render_frames", lambda image, *args: (image, image))

    assert app.main([]) == EXIT_VIRTUAL_CAMERA_LOST


class _NullContext:
    def __enter__(self) -> "_NullContext":
        return self

    def __exit__(self, *args: object) -> None:
        pass


class _FakeCapture:
    def read(self) -> tuple[bool, Image]:
        return True, camera_image()

    def release(self) -> None:
        pass
