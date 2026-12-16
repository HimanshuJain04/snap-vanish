import argparse
import contextlib
import logging
import sys
import time
from collections.abc import Callable
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType

import cv2
import numpy as np
from PySide6.QtCore import QCameraPermission, QCoreApplication, QEvent
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle

from snap_vanish.engine import Capture, Engine
from snap_vanish.errors import SetupError
from snap_vanish.gui.bridge import Bridge
from snap_vanish.gui.checks import CheckRunner, grade_camera_permission
from snap_vanish.gui.preferences import Preferences
from snap_vanish.gui.updates import Updates
from snap_vanish.gui.worker import EngineWorker
from snap_vanish.hands import HandTracker
from snap_vanish.paths import APPLICATION_NAME, LOG_DIRECTORY
from snap_vanish.segment import PersonSegmenter
from snap_vanish.session import EXIT_SETUP_FAILED
from snap_vanish.settings import (
    CONFIG_PATH,
    LAST_PROFILE_PATH,
    Settings,
    choose_profile,
    load_settings,
)
from snap_vanish.setup_checks import (
    CheckResult,
    check_obs_installed,
    check_obs_running,
    check_virtual_camera_extension,
    is_reduce_motion_on,
)

logger = logging.getLogger(__name__)

QML_IMPORT_DIRECTORY = Path(__file__).resolve().parent / "qml"
QML_MODULE = "SnapVanish"
QML_MAIN_TYPE = "Main"
CONTROLS_STYLE = "Basic"
LOG_FILE_BYTES = 1_000_000
LOG_BACKUP_COUNT = 3
LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
WORKER_STOP_SECONDS = 2.0
FAKE_CAMERA_FPS = 30
CONFIG_FALLBACK_NOTE = (
    "snap-vanish is using the default settings until this is fixed. Changing a setting here "
    "replaces that file."
)


class StillPictureCapture:
    """A camera stand-in that shows one picture at FAKE_CAMERA_FPS, for screenshots."""

    def __init__(self, path: Path) -> None:
        picture = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if picture is None:
            raise SetupError(f"could not read {path} for --fake-camera; use a PNG or JPEG")
        self._picture = np.asarray(picture, dtype=np.uint8)

    def read(self) -> tuple[bool, object]:
        time.sleep(1 / FAKE_CAMERA_FPS)
        return True, self._picture.copy()

    def release(self) -> None:
        return None


def load_settings_for_app(path: Path = CONFIG_PATH) -> tuple[Settings, str]:
    """The settings in `path`, or defaults plus a warning naming the problem."""
    try:
        return load_settings(path), ""
    except SetupError as error:
        logger.warning("%s", error)
        return Settings(), f"{error}. {CONFIG_FALLBACK_NOTE}"


def create_window(
    engine: QQmlApplicationEngine, bridge: Bridge, preferences: Preferences, updates: Updates
) -> bool:
    """Load the main window into `engine`; False when QML failed to load."""
    if QQuickStyle.name() != CONTROLS_STYLE:
        QQuickStyle.setStyle(CONTROLS_STYLE)
    engine.addImportPath(str(QML_IMPORT_DIRECTORY))
    engine.setInitialProperties({"bridge": bridge, "preferences": preferences, "updates": updates})
    engine.loadFromModule(QML_MODULE, QML_MAIN_TYPE)
    return bool(engine.rootObjects())


def close_window(engine: QQmlApplicationEngine) -> None:
    """Destroy the window now, while the objects its bindings read are still alive."""
    for root in engine.rootObjects():
        root.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def configure_logging() -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    file_error: OSError | None = None
    try:
        LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)
        handlers.append(
            RotatingFileHandler(
                LOG_DIRECTORY / f"{APPLICATION_NAME}.log",
                maxBytes=LOG_FILE_BYTES,
                backupCount=LOG_BACKUP_COUNT,
                encoding="utf-8",
            )
        )
    except OSError as error:
        file_error = error
    logging.basicConfig(level=logging.INFO, format=LOG_FORMAT, handlers=handlers)
    sys.excepthook = log_uncaught_error
    if file_error is not None:
        logger.warning("could not write the log file in %s: %s", LOG_DIRECTORY, file_error)


def log_uncaught_error(
    error_type: type[BaseException], error: BaseException, traceback: TracebackType | None
) -> None:
    """sys.excepthook: uncaught errors, including those raised in Qt slots, reach the log file."""
    logger.critical("uncaught error", exc_info=(error_type, error, traceback))


def parse_arguments(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="snap-vanish-app", allow_abbrev=False)
    parser.add_argument("--fake-camera", type=Path, help=argparse.SUPPRESS)
    arguments, unknown = parser.parse_known_args(argv)
    if unknown:
        logger.debug("leaving arguments to Qt: %s", unknown)
    return arguments


def run(arguments: argparse.Namespace, application: QGuiApplication) -> int:
    settings, warning = load_settings_for_app()
    profile = choose_profile(None, settings, LAST_PROFILE_PATH)
    with contextlib.ExitStack() as stack:
        tracker = stack.enter_context(HandTracker())
        segmenter = stack.enter_context(PersonSegmenter())
        engine = make_engine(arguments, settings, profile, tracker, segmenter)
        if settings.should_send_on_launch:
            engine.set_sending(True)
        checks = make_check_runner(application, lambda: bridge.is_camera_working())
        bridge = Bridge(
            engine, warning, is_reduced_motion=is_reduce_motion_on(), check_scheduler=checks
        )
        checks.updated.connect(bridge.set_checks)
        stack.callback(checks.shutdown)
        preferences = Preferences(engine, settings)
        updates = Updates()
        stack.callback(updates.shutdown)
        worker = EngineWorker(engine)
        worker.frameReady.connect(lambda: show_latest(worker, bridge))
        qml_engine = QQmlApplicationEngine()
        if not create_window(qml_engine, bridge, preferences, updates):
            logger.error("the window failed to load; see the QML errors above")
            return EXIT_SETUP_FAILED
        worker.start()
        checks.start()
        updates.check()
        exit_code = application.exec()
        preferences.finishRemoval()
        close_window(qml_engine)
        if not worker.stop(WORKER_STOP_SECONDS):
            logger.error(
                "the engine did not stop within %.0f s; leaving its models open until exit",
                WORKER_STOP_SECONDS,
            )
            checks.shutdown()
            stack.pop_all()
        return exit_code


def make_check_runner(
    application: QGuiApplication, is_camera_working: Callable[[], bool]
) -> CheckRunner:
    def check_camera() -> CheckResult:
        permission = application.checkPermission(QCameraPermission())
        return grade_camera_permission(permission, is_camera_working())

    return CheckRunner(
        {
            "obs": check_obs_installed,
            "extension": check_virtual_camera_extension,
            "obsRunning": check_obs_running,
        },
        camera=check_camera,
    )


def make_engine(
    arguments: argparse.Namespace,
    settings: Settings,
    profile: str,
    tracker: HandTracker,
    segmenter: PersonSegmenter,
) -> Engine:
    if arguments.fake_camera is None:
        return Engine(settings, profile, tracker, segmenter)
    still = StillPictureCapture(arguments.fake_camera)

    def open_still(index: int, width: int, height: int) -> Capture:
        return still

    return Engine(settings, profile, tracker, segmenter, open_capture=open_still)


def show_latest(worker: EngineWorker, bridge: Bridge) -> None:
    frame = worker.take_frame()
    if frame is not None:
        bridge.show_frame(frame)


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    application = QGuiApplication(sys.argv if argv is None else argv)
    application.setApplicationName(APPLICATION_NAME)
    arguments = parse_arguments((sys.argv if argv is None else argv)[1:])
    try:
        return run(arguments, application)
    except SetupError as error:
        logger.error("%s", error)
        return EXIT_SETUP_FAILED


if __name__ == "__main__":
    sys.exit(main())
