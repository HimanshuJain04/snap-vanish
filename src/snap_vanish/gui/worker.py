import threading

from PySide6.QtCore import QObject, Signal

from snap_vanish.engine import Engine, EngineFrame


class LatestFrame[Item]:
    """Holds only the newest item, so a slow window skips frames instead of queueing them."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._item: Item | None = None

    def put(self, item: Item) -> bool:
        """True when the holder was empty, meaning the reader needs a wake-up."""
        with self._lock:
            was_empty = self._item is None
            self._item = item
        return was_empty

    def take(self) -> Item | None:
        with self._lock:
            item, self._item = self._item, None
        return item


class EngineWorker(QObject):
    """Runs `engine` on its own thread; `frameReady` fires on the window thread."""

    frameReady = Signal()

    def __init__(self, engine: Engine) -> None:
        super().__init__()
        self._engine = engine
        self._stop = threading.Event()
        self._latest: LatestFrame[EngineFrame] = LatestFrame()
        self._thread = threading.Thread(
            target=self._engine.run, args=(self._stop, self._deliver), name="engine", daemon=True
        )

    def start(self) -> None:
        self._thread.start()

    def stop(self, timeout_seconds: float) -> None:
        self._stop.set()
        self._thread.join(timeout_seconds)

    def take_frame(self) -> EngineFrame | None:
        return self._latest.take()

    def _deliver(self, frame: EngineFrame) -> None:
        if self._latest.put(frame):
            self.frameReady.emit()
