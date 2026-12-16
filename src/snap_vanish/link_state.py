from enum import Enum


class LinkState(Enum):
    """How a link the app depends on (camera, OBS, virtual camera) is doing right now."""

    OK = "ok"
    WARNING = "warning"
    MISSING = "missing"
    OFF = "off"
