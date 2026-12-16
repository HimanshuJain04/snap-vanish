import http.client
import json
import logging
import re
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from importlib import metadata
from typing import Any, Protocol

from snap_vanish.paths import APPLICATION_NAME

logger = logging.getLogger(__name__)

LATEST_RELEASE_URL = "https://api.github.com/repos/HimanshuJain04/snap-vanish/releases/latest"
RELEASES_URL_PREFIX = "https://github.com/HimanshuJain04/snap-vanish/releases/"
DMG_ASSET_NAME = "snap-vanish.dmg"
REQUEST_TIMEOUT_SECONDS = 5
UNKNOWN_VERSION = "unknown"
VERSION_PATTERN = re.compile(r"^v?(\d+(?:\.\d+)*)$")
GITHUB_JSON = "application/vnd.github+json"


@dataclass(frozen=True)
class Release:
    version: str
    page_url: str
    download_url: str


class Response(Protocol):
    def read(self) -> bytes: ...

    def __enter__(self) -> "Response": ...

    def __exit__(self, *arguments: object) -> None: ...


Opener = Callable[[urllib.request.Request, float], Response]


def current_version() -> str:
    """The installed snap-vanish version, or UNKNOWN_VERSION when its metadata is missing."""
    try:
        return metadata.version(APPLICATION_NAME)
    except metadata.PackageNotFoundError:
        return UNKNOWN_VERSION


def parse_version(text: str) -> tuple[int, ...] | None:
    match = VERSION_PATTERN.match(text.strip())
    if match is None:
        return None
    return tuple(int(part) for part in match.group(1).split("."))


def open_url(request: urllib.request.Request, timeout: float) -> Response:
    response: Response = urllib.request.urlopen(request, timeout=timeout)
    return response


def fetch_latest_release(opener: Opener = open_url) -> Release | None:
    """The latest GitHub release, or None with a warning when it cannot be fetched or read."""
    request = urllib.request.Request(
        LATEST_RELEASE_URL,
        headers={"Accept": GITHUB_JSON, "User-Agent": f"{APPLICATION_NAME}/{current_version()}"},
    )
    try:
        with opener(request, REQUEST_TIMEOUT_SECONDS) as response:
            body = json.loads(response.read())
    except (OSError, http.client.HTTPException, ValueError) as error:
        logger.warning("could not check for updates: %s", error)
        return None
    return read_release(body)


def read_release(body: Any) -> Release | None:
    if not isinstance(body, dict):
        return None
    version = parse_version(str(body.get("tag_name", "")))
    page_url = str(body.get("html_url", ""))
    if version is None or not is_release_link(page_url):
        return None
    listed_assets = body.get("assets")
    assets: list[Any] = listed_assets if isinstance(listed_assets, list) else []
    download_url = next(
        (
            str(asset.get("browser_download_url"))
            for asset in assets
            if isinstance(asset, dict)
            and asset.get("name") == DMG_ASSET_NAME
            and is_release_link(str(asset.get("browser_download_url")))
        ),
        page_url,
    )
    return Release(".".join(str(part) for part in version), page_url, download_url)


def is_release_link(url: str) -> bool:
    """True only for HTTPS links under this repository's GitHub releases."""
    return url.startswith(RELEASES_URL_PREFIX)


def find_newer_release(current: str, release: Release | None) -> Release | None:
    """`release` when it is newer than `current`; None when it is not or either is unreadable."""
    running = parse_version(current)
    latest = parse_version(release.version) if release is not None else None
    if running is None or latest is None or latest <= running:
        return None
    return release
