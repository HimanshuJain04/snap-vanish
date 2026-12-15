from pathlib import Path

import cv2
import numpy as np
import pytest
from hand_poses import OPEN, make_hand

from snap_vanish import app
from snap_vanish.app import LiveState, Pipeline, render_frames
from snap_vanish.camera import Image
from snap_vanish.compositing import load_background
from snap_vanish.errors import SetupError
from snap_vanish.hands import Hand
from snap_vanish.segment import Mask
from snap_vanish.session import EXIT_SETUP_FAILED, EXIT_VIRTUAL_CAMERA_LOST, mirror
from snap_vanish.settings import Settings

WIDTH = 1280
HEIGHT = 720


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    last_profile = tmp_path / "last_profile"
    monkeypatch.setattr(app, "load_settings", lambda: Settings())
    monkeypatch.setattr(app, "LAST_PROFILE_PATH", last_profile)
    return last_profile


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
    monkeypatch.setattr(app, "open_camera", lambda *args: _FakeCapture())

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
    monkeypatch.setattr(app, "open_camera", lambda *args: _FakeCapture())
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


class CountingSegmenter(LeftHalfSegmenter):
    def __init__(self) -> None:
        self.calls = 0

    def mask(self, frame_bgr: Image, timestamp_ms: int) -> Mask:
        self.calls += 1
        return super().mask(frame_bgr, timestamp_ms)


def vanish_at(snap_ms: int) -> tuple[Pipeline, LiveState, CountingSegmenter]:
    segmenter = CountingSegmenter()
    pipeline = make_pipeline()
    pipeline.segmenter = segmenter
    state = LiveState(is_overlay_visible=False, is_vanish_requested=True)
    render_frames(camera_image(), snap_ms, pipeline, state)
    return pipeline, state, segmenter


def test_vanish_runs_dissolve_then_background_then_returns() -> None:
    pipeline, state, _ = vanish_at(1000)
    live, _ = render_frames(camera_image(), 0, make_pipeline(), LiveState())

    gone, _ = render_frames(camera_image(), 1000 + 5000, pipeline, state)
    returning, _ = render_frames(camera_image(), 1000 + 8250, pipeline, state)
    back, _ = render_frames(camera_image(), 1000 + 9000, pipeline, state)

    np.testing.assert_array_equal(gone, pipeline.background)
    assert tuple(returning[HEIGHT // 2, 0]) == (5, 10, 15)
    np.testing.assert_array_equal(back, live)


def test_dissolve_frame_differs_from_live_and_from_background() -> None:
    pipeline, state, _ = vanish_at(1000)
    live, _ = render_frames(camera_image(), 0, make_pipeline(), LiveState())

    dissolving, _ = render_frames(camera_image(), 1000 + 800, pipeline, state)

    assert not np.array_equal(dissolving, live)
    assert not np.array_equal(dissolving, pipeline.background)


def test_segmentation_is_skipped_while_dissolving_and_gone() -> None:
    pipeline, state, segmenter = vanish_at(1000)
    calls_at_snap = segmenter.calls

    for timestamp_ms in (1500, 2500, 5000, 8500):
        render_frames(camera_image(), timestamp_ms, pipeline, state)

    assert segmenter.calls == calls_at_snap


def test_vanish_request_is_used_up_by_the_next_frame() -> None:
    pipeline, state, _ = vanish_at(1000)
    state.is_vanish_requested = True

    render_frames(camera_image(), 1000 + 5000, pipeline, state)

    assert not state.is_vanish_requested


def test_switching_profile_loads_its_background_and_remembers_it(
    tmp_path: Path, isolated_settings: Path
) -> None:
    picture = tmp_path / "zoom.png"
    cv2.imwrite(str(picture), np.full((HEIGHT, WIDTH, 3), (1, 2, 3), dtype=np.uint8))
    pipeline, state = make_pipeline(), LiveState()

    app.switch_profile("zoom", pipeline, state, Settings(backgrounds={"zoom": picture}))

    assert state.profile == "zoom"
    assert tuple(pipeline.background[0, 0]) == (1, 2, 3)
    assert isolated_settings.read_text(encoding="utf-8").strip() == "zoom"


def test_profile_with_a_missing_picture_falls_back_to_the_default_background(
    tmp_path: Path,
) -> None:
    pipeline, state = make_pipeline(), LiveState()
    settings = Settings(backgrounds={"teams": tmp_path / "missing.png"})

    app.switch_profile("teams", pipeline, state, settings)

    assert state.profile == "teams"
    np.testing.assert_array_equal(pipeline.background, load_background(None, WIDTH, HEIGHT))


def test_configured_camera_size_and_settings_reach_the_app(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(camera_index=2, width=640, height=360)
    camera_calls: list[tuple[object, ...]] = []
    virtual_camera_calls: list[tuple[object, ...]] = []
    loop_calls: list[tuple[object, ...]] = []

    def record_camera(*args: object) -> _FakeCapture:
        camera_calls.append(args)
        return _FakeCapture()

    def record_virtual_camera(*args: object) -> None:
        virtual_camera_calls.append(args)
        raise SetupError("stop here")

    def record_loop(*args: object) -> int:
        loop_calls.append(args)
        return 0

    monkeypatch.setattr(app, "load_settings", lambda: settings)
    monkeypatch.setattr(app, "HandTracker", lambda: _NullContext())
    monkeypatch.setattr(app, "PersonSegmenter", lambda: _NullContext())
    monkeypatch.setattr(app, "open_camera", record_camera)
    monkeypatch.setattr(app, "open_virtual_camera", record_virtual_camera)
    monkeypatch.setattr(app, "run_loop", record_loop)

    assert app.main([]) == EXIT_SETUP_FAILED
    assert app.main(["--no-virtual-camera"]) == 0

    assert camera_calls[-1] == (2, 640, 360)
    assert virtual_camera_calls == [(640, 360)]
    _, pipeline, loop_settings, profile = loop_calls[0]
    assert loop_settings is settings
    assert profile == "meet"
    assert isinstance(pipeline, Pipeline)
    assert pipeline.background.shape == (360, 640, 3)


def preview_at_wrist(timestamp_ms: int, pipeline: Pipeline, state: LiveState) -> bool:
    """True when the preview shows a landmark over the wrist, not the plain mirrored output."""
    output, preview = render_frames(camera_image(), timestamp_ms, pipeline, state)
    wrist_x, wrist_y = (int(value) for value in make_hand(OPEN).points[0])
    mirrored_x = WIDTH - 1 - wrist_x
    return tuple(preview[wrist_y, mirrored_x]) != tuple(mirror(output)[wrist_y, mirrored_x])


def test_hand_landmarks_are_hidden_from_the_preview_while_vanished() -> None:
    pipeline, state, _ = vanish_at(1000)
    state.is_overlay_visible = True

    assert not preview_at_wrist(1000 + 1500, pipeline, state)
    assert not preview_at_wrist(1000 + 5000, pipeline, state)
    assert preview_at_wrist(1000 + 20000, pipeline, state)
