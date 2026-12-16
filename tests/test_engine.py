import logging
import threading
from pathlib import Path

import cv2
import numpy as np
import pytest
from fakes import HEIGHT, WIDTH, LeftHalfSegmenter, StillTracker, camera_image

from snap_vanish import app
from snap_vanish.camera import FULL_HD_HEIGHT, FULL_HD_WIDTH, Image
from snap_vanish.engine import Engine, EngineFrame
from snap_vanish.errors import SetupError
from snap_vanish.hands import Hand
from snap_vanish.link_state import LinkState
from snap_vanish.session import mirror
from snap_vanish.settings import Settings, read_last_profile
from snap_vanish.timeline import EffectState, EffectTimings

STOP_TIMEOUT_SECONDS = 1.0


@pytest.fixture(autouse=True)
def isolated_profile(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    last_profile = tmp_path / "last_profile"
    monkeypatch.setattr(app, "LAST_PROFILE_PATH", last_profile)
    monkeypatch.setattr("snap_vanish.camera.READ_RETRY_DELAY_SECONDS", 0)
    return last_profile


class ScriptedCapture:
    def __init__(self, frame_count: int | None = None) -> None:
        self.frames_left = frame_count
        self.is_released = False

    def read(self) -> tuple[bool, object]:
        if self.frames_left is not None:
            if self.frames_left == 0:
                return False, None
            self.frames_left -= 1
        return True, camera_image()

    def release(self) -> None:
        self.is_released = True


class RecordingOutput:
    device = "OBS Virtual Camera"

    def __init__(self) -> None:
        self.sent: list[Image] = []
        self.is_closed = False
        self.is_failing = False

    def send(self, frame: Image) -> None:
        if self.is_failing:
            raise RuntimeError("extension went away")
        self.sent.append(frame)

    def close(self) -> None:
        self.is_closed = True


class FakeClock:
    def __init__(self) -> None:
        self.seconds = 0.0

    def __call__(self) -> float:
        return self.seconds


class Harness:
    def __init__(self, captures: list[ScriptedCapture], settings: Settings | None = None) -> None:
        self.captures = list(captures)
        self.opened: list[tuple[int, int, int]] = []
        self.outputs: list[RecordingOutput] = []
        self.clock = FakeClock()
        self.engine = Engine(
            settings or Settings(width=WIDTH, height=HEIGHT),
            "meet",
            StillTracker(),
            LeftHalfSegmenter(),
            open_capture=self.open_capture,
            open_output=self.open_output,
            now=self.clock,
        )

    def open_capture(self, index: int, width: int, height: int) -> ScriptedCapture:
        self.opened.append((index, width, height))
        if not self.captures:
            raise SetupError(f"Could not open camera {index}.")
        return self.captures.pop(0)

    def open_output(self, width: int, height: int) -> RecordingOutput:
        output = RecordingOutput()
        self.outputs.append(output)
        return output


def test_step_returns_mirrored_preview_and_ok_status() -> None:
    harness = Harness([ScriptedCapture()])
    harness.engine.set_sending(True)

    frame = harness.engine.step()

    np.testing.assert_array_equal(frame.preview, mirror(harness.outputs[0].sent[-1]))
    assert frame.status.camera is LinkState.OK
    assert frame.status.sending is LinkState.OK
    assert frame.status.is_hand_visible


def test_sending_is_off_until_switched_on() -> None:
    harness = Harness([ScriptedCapture()])

    frame = harness.engine.step()

    assert harness.outputs == []
    assert frame.status.sending is LinkState.OFF


def test_vanish_command_starts_dissolve() -> None:
    harness = Harness([ScriptedCapture()])
    harness.engine.step()

    harness.engine.vanish()
    frame = harness.engine.step()

    assert frame.status.effect_state is EffectState.DISSOLVING


def test_switch_profile_changes_background_and_saves_last_profile(
    isolated_profile: Path, tmp_path: Path
) -> None:
    picture = tmp_path / "zoom.png"
    cv2.imwrite(str(picture), np.full((HEIGHT, WIDTH, 3), (0, 0, 255), dtype=np.uint8))
    settings = Settings(width=WIDTH, height=HEIGHT, backgrounds={"zoom": picture})
    harness = Harness([ScriptedCapture()], settings)

    harness.engine.switch_profile("zoom")
    frame = harness.engine.step()

    assert frame.status.profile == "zoom"
    assert read_last_profile(isolated_profile) == "zoom"
    assert tuple(frame.preview[HEIGHT // 2, 0]) == (0, 0, 255)


def test_camera_loss_reports_and_recovers() -> None:
    first = ScriptedCapture(frame_count=1)
    harness = Harness([first, ScriptedCapture()])
    live = harness.engine.step()

    lost = harness.engine.step()

    assert lost.status.camera is LinkState.MISSING
    assert first.is_released
    assert lost.preview.max() < live.preview.max()

    harness.clock.seconds += 2.1
    recovered = harness.engine.step()

    assert recovered.status.camera is LinkState.OK
    assert len(harness.opened) == 2


def test_camera_that_never_opens_retries_every_two_seconds() -> None:
    harness = Harness([])

    first = harness.engine.step()
    harness.clock.seconds += 1.0
    harness.engine.step()
    harness.clock.seconds += 1.1
    harness.engine.step()

    assert first.status.camera is LinkState.MISSING
    assert "Could not open camera 0" in first.status.camera_detail
    assert first.preview.shape == (HEIGHT, WIDTH, 3)
    assert len(harness.opened) == 2


def test_virtual_camera_loss_stops_sending_without_stopping_engine() -> None:
    harness = Harness([ScriptedCapture()])
    harness.engine.set_sending(True)
    harness.engine.step()
    output = harness.outputs[0]
    output.is_failing = True

    lost = harness.engine.step()
    output.is_failing = False
    harness.engine.step()

    assert lost.status.sending is LinkState.MISSING
    assert "Quit OBS" in lost.status.sending_detail
    assert "extension went away" in lost.status.sending_detail
    assert lost.status.camera is LinkState.OK
    assert output.is_closed
    assert len(output.sent) == 1


def test_obs_missing_when_switching_on_reports_without_raising() -> None:
    harness = Harness([ScriptedCapture()])

    def refuse(width: int, height: int) -> RecordingOutput:
        raise SetupError("'obs' backend: OBS Virtual Camera is not installed\nhint")

    harness.engine = Engine(
        Settings(width=WIDTH, height=HEIGHT),
        "meet",
        StillTracker(),
        LeftHalfSegmenter(),
        open_capture=harness.open_capture,
        open_output=refuse,
        now=harness.clock,
    )
    harness.engine.set_sending(True)

    frame = harness.engine.step()

    assert frame.status.sending is LinkState.MISSING
    assert "not installed" in frame.status.sending_detail
    assert "\n" not in frame.status.sending_detail


def test_set_sending_false_closes_output() -> None:
    harness = Harness([ScriptedCapture()])
    harness.engine.set_sending(True)
    harness.engine.step()

    harness.engine.set_sending(False)
    frame = harness.engine.step()

    assert harness.outputs[0].is_closed
    assert frame.status.sending is LinkState.OFF


def test_apply_settings_with_new_camera_reopens_capture() -> None:
    first = ScriptedCapture()
    harness = Harness([first, ScriptedCapture()])
    harness.engine.step()

    harness.engine.apply_settings(Settings(camera_index=1, width=WIDTH, height=HEIGHT))
    harness.engine.step()

    assert first.is_released
    assert harness.opened == [
        (0, FULL_HD_WIDTH, FULL_HD_HEIGHT),
        (1, FULL_HD_WIDTH, FULL_HD_HEIGHT),
    ]


def test_new_size_keeps_the_camera_open() -> None:
    capture = ScriptedCapture()
    harness = Harness([capture])
    harness.engine.step()

    harness.engine.apply_settings(Settings(width=WIDTH // 2, height=HEIGHT // 2))
    frame = harness.engine.step()

    assert not capture.is_released
    assert len(harness.opened) == 1
    assert frame.preview.shape == (HEIGHT // 2, WIDTH // 2, 3)


def test_camera_opens_at_full_hd_whatever_the_output_size() -> None:
    harness = Harness([ScriptedCapture()], Settings(width=WIDTH // 2, height=HEIGHT // 2))

    harness.engine.step()

    assert harness.opened == [(0, FULL_HD_WIDTH, FULL_HD_HEIGHT)]


def test_camera_opens_at_an_output_size_above_full_hd() -> None:
    harness = Harness([ScriptedCapture()], Settings(width=3840, height=2160))

    harness.engine.step()

    assert harness.opened == [(0, 3840, 2160)]


def test_new_timings_mid_effect_keep_the_effect_running() -> None:
    harness = Harness([ScriptedCapture()])
    harness.engine.step()
    harness.engine.vanish()
    harness.engine.step()
    timings = EffectTimings(dissolve_ms=60_000)

    harness.engine.apply_settings(Settings(width=WIDTH, height=HEIGHT, timings=timings))
    frame = harness.engine.step()

    assert frame.status.effect_state is EffectState.DISSOLVING


def test_new_timings_shorten_the_next_effect() -> None:
    harness = Harness([ScriptedCapture()])
    harness.engine.step()
    timings = EffectTimings(dissolve_ms=1)

    harness.engine.apply_settings(Settings(width=WIDTH, height=HEIGHT, timings=timings))
    harness.engine.vanish()
    harness.engine.step()
    frame = harness.engine.step()

    assert frame.status.effect_state is EffectState.GONE


def test_new_size_mid_dissolve_returns_live_at_the_new_size() -> None:
    harness = Harness([ScriptedCapture(), ScriptedCapture()])
    harness.engine.set_sending(True)
    harness.engine.step()
    harness.engine.vanish()
    harness.engine.step()

    harness.engine.apply_settings(Settings(width=WIDTH // 2, height=HEIGHT // 2))
    frame = harness.engine.step()

    assert frame.status.effect_state is EffectState.LIVE
    assert frame.preview.shape == (HEIGHT // 2, WIDTH // 2, 3)
    assert harness.outputs[-1].sent[-1].shape == (HEIGHT // 2, WIDTH // 2, 3)


def test_new_size_while_camera_is_lost_resizes_the_preview() -> None:
    harness = Harness([])
    harness.engine.step()

    harness.engine.apply_settings(Settings(width=WIDTH // 2, height=HEIGHT // 2))
    frame = harness.engine.step()

    assert frame.preview.shape == (HEIGHT // 2, WIDTH // 2, 3)


def test_unexpected_error_reports_a_stopped_engine_and_releases() -> None:
    capture = ScriptedCapture()
    harness = Harness([capture])

    class ExplodingTracker:
        def track(self, frame_bgr: Image, timestamp_ms: int) -> list[Hand]:
            raise ValueError("model crashed")

    harness.engine = Engine(
        Settings(width=WIDTH, height=HEIGHT),
        "meet",
        ExplodingTracker(),
        LeftHalfSegmenter(),
        open_capture=harness.open_capture,
        open_output=harness.open_output,
        now=harness.clock,
    )
    harness.engine.set_sending(True)
    frames: list[EngineFrame] = []

    harness.engine.run(threading.Event(), frames.append)

    assert frames[-1].status.camera is LinkState.MISSING
    assert frames[-1].status.sending is LinkState.MISSING
    assert "Something went wrong" in frames[-1].status.error
    assert capture.is_released
    assert harness.outputs[-1].is_closed


def test_lost_camera_sends_the_background_to_meetings() -> None:
    harness = Harness([ScriptedCapture(frame_count=1)])
    harness.engine.set_sending(True)
    harness.engine.step()

    frame = harness.engine.step()

    assert frame.status.camera is LinkState.MISSING
    assert frame.status.sending is LinkState.OK
    assert harness.outputs[0].sent[-1].shape == (HEIGHT, WIDTH, 3)
    assert not np.array_equal(harness.outputs[0].sent[-1], harness.outputs[0].sent[0])


def test_run_stops_and_releases_on_stop_event() -> None:
    capture = ScriptedCapture()
    harness = Harness([capture])
    harness.engine.set_sending(True)
    stop = threading.Event()
    frames: list[EngineFrame] = []

    def collect(frame: EngineFrame) -> None:
        frames.append(frame)
        if len(frames) == 3:
            stop.set()

    thread = threading.Thread(target=harness.engine.run, args=(stop, collect))
    thread.start()
    thread.join(STOP_TIMEOUT_SECONDS)

    assert not thread.is_alive()
    assert len(frames) == 3
    assert capture.is_released
    assert harness.outputs[0].is_closed


def test_close_twice_is_safe() -> None:
    harness = Harness([ScriptedCapture()])
    harness.engine.set_sending(True)
    harness.engine.step()

    harness.engine.close()
    harness.engine.close()

    assert harness.outputs[0].is_closed


def test_camera_problem_is_logged_once_not_every_retry(caplog: pytest.LogCaptureFixture) -> None:
    harness = Harness([])

    with caplog.at_level(logging.WARNING, logger="snap_vanish.engine"):
        for _ in range(3):
            harness.engine.step()
            harness.clock.seconds += 2.1

    assert len(caplog.records) == 1


def test_unknown_profile_is_refused_before_it_reaches_the_engine(isolated_profile: Path) -> None:
    harness = Harness([ScriptedCapture()])

    with pytest.raises(ValueError, match="skype"):
        harness.engine.switch_profile("skype")
    frame = harness.engine.step()

    assert frame.status.profile == "meet"
    assert read_last_profile(isolated_profile) is None


def test_timing_change_keeps_the_loaded_background(monkeypatch: pytest.MonkeyPatch) -> None:
    harness = Harness([ScriptedCapture()])
    harness.engine.step()
    loads: list[str] = []
    real_load = app.load_profile_background

    def counting_load(name: str, settings: Settings) -> Image:
        loads.append(name)
        return real_load(name, settings)

    monkeypatch.setattr("snap_vanish.engine.load_profile_background", counting_load)
    timings = EffectTimings(gone_ms=7000)

    harness.engine.apply_settings(Settings(width=WIDTH, height=HEIGHT, timings=timings))
    harness.engine.step()

    assert loads == []


def test_picture_change_reloads_the_background(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    harness = Harness([ScriptedCapture()])
    harness.engine.step()
    loads: list[str] = []
    real_load = app.load_profile_background

    def counting_load(name: str, settings: Settings) -> Image:
        loads.append(name)
        return real_load(name, settings)

    monkeypatch.setattr("snap_vanish.engine.load_profile_background", counting_load)
    picture = tmp_path / "office.png"
    cv2.imwrite(str(picture), np.full((HEIGHT, WIDTH, 3), 40, dtype=np.uint8))

    harness.engine.apply_settings(
        Settings(width=WIDTH, height=HEIGHT, backgrounds={"meet": picture})
    )
    harness.engine.step()

    assert loads == ["meet"]
