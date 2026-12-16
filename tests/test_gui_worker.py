import threading
import time
from collections.abc import Callable

from PySide6.QtGui import QGuiApplication
from test_bridge import STATUS, frame_with

from snap_vanish.engine import EngineFrame
from snap_vanish.gui.worker import EngineWorker, LatestFrame


def test_latest_frame_keeps_only_the_newest() -> None:
    mailbox: LatestFrame[int] = LatestFrame()

    is_first_new = mailbox.put(1)
    is_second_new = mailbox.put(2)

    assert is_first_new
    assert not is_second_new
    assert mailbox.take() == 2
    assert mailbox.take() is None


def test_latest_frame_is_safe_across_threads() -> None:
    mailbox: LatestFrame[int] = LatestFrame()
    writers = [threading.Thread(target=mailbox.put, args=(number,)) for number in range(50)]
    for writer in writers:
        writer.start()
    for writer in writers:
        writer.join()

    assert mailbox.take() in range(50)
    assert mailbox.take() is None


class LoopingEngine:
    def __init__(self, is_stoppable: bool = True) -> None:
        self.is_stoppable = is_stoppable
        self.release = threading.Event()

    def run(self, stop: threading.Event, on_frame: Callable[[EngineFrame], None]) -> None:
        while not (stop.is_set() and self.is_stoppable) and not self.release.is_set():
            on_frame(frame_with(STATUS))
            time.sleep(0.001)


def test_frames_reach_the_window_thread(qt_application: QGuiApplication) -> None:
    worker = EngineWorker(LoopingEngine())
    receiving_threads: list[int] = []
    worker.frameReady.connect(lambda: receiving_threads.append(threading.get_ident()))

    worker.start()
    deadline = time.monotonic() + 2
    while not receiving_threads and time.monotonic() < deadline:
        qt_application.processEvents()
    is_stopped = worker.stop(1.0)

    assert receiving_threads
    assert set(receiving_threads) == {threading.get_ident()}
    assert is_stopped
    assert isinstance(worker.take_frame(), EngineFrame)


def test_stop_reports_an_engine_that_will_not_stop(qt_application: QGuiApplication) -> None:
    engine = LoopingEngine(is_stoppable=False)
    worker = EngineWorker(engine)
    worker.start()

    is_stopped = worker.stop(0.05)
    engine.release.set()

    assert not is_stopped
