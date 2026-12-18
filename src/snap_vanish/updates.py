import http.client
import json
import logging
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from importlib import metadata
from typing import Any, Protocol

import certifi

from snap_vanish.paths import APPLICATION_NAME

logger = logging.getLogger(__name__)

LATEST_RELEASE_URL = "https://api.github.com/repos/HimanshuJain04/snap-vanish/releases/latest"
RELEASES_SCHEME = "https"
RELEASES_HOST = "github.com"
RELEASES_PATH_PREFIX = "/HimanshuJain04/snap-vanish/releases/"
PARENT_SEGMENT = ".."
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


class CheckProblem(Enum):
    NETWORK = "network"
    SERVICE = "service"
    UNREADABLE = "unreadable"


@dataclass(frozen=True)
class UpdateCheckResult:
    """Exactly one of `release` and `problem` is set."""

    release: Release | None
    problem: CheckProblem | None


class Response(Protocol):
    def read(self) -> bytes: ...

    def __enter__(self) -> "Response": ...

    def __exit__(self, *arguments: object) -> None: ...


Opener = Callable[[urllib.request.Request, float], Response]


def current_version() -> str:
    """The installed snap-vanish version, or UNKNOWN_VERSION when its metadata is missing."""
    try:
        return metadata.version(APPLICATION_NAME)
    except (metadata.PackageNotFoundError, ValueError) as error:
        logger.warning("cannot read the snap-vanish version: %s", error)
        return UNKNOWN_VERSION


def parse_version(text: str) -> tuple[int, ...] | None:
    match = VERSION_PATTERN.match(text.strip())
    if match is None:
        return None
    return tuple(int(part) for part in match.group(1).split("."))


def open_url(request: urllib.request.Request, timeout: float) -> Response:
    context = ssl.create_default_context(cafile=certifi.where())
    response: Response = urllib.request.urlopen(request, timeout=timeout, context=context)
    return response


def fetch_latest_release(opener: Opener = open_url) -> UpdateCheckResult:
    """The latest GitHub release, or the problem that stopped the check, logged as a warning."""
    request = urllib.request.Request(
        LATEST_RELEASE_URL,
        headers={"Accept": GITHUB_JSON, "User-Agent": f"{APPLICATION_NAME}/{current_version()}"},
    )
    try:
        with opener(request, REQUEST_TIMEOUT_SECONDS) as response:
            body = json.loads(response.read())
    except urllib.error.HTTPError as error:
        logger.warning("could not check for updates: GitHub answered %s", error.code)
        return UpdateCheckResult(None, CheckProblem.SERVICE)
    except (OSError, http.client.HTTPException) as error:
        logger.warning("could not check for updates: %s", error)
        return UpdateCheckResult(None, CheckProblem.NETWORK)
    except ValueError as error:
        logger.warning("could not read the latest release: %s", error)
        return UpdateCheckResult(None, CheckProblem.UNREADABLE)
    release = read_release(body)
    if release is None:
        logger.warning("could not read the latest release: unexpected tag or links in %.200s", body)
        return UpdateCheckResult(None, CheckProblem.UNREADABLE)
    return UpdateCheckResult(release, None)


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
    """True only for HTTPS links on github.com under this repository's releases."""
    parts = urllib.parse.urlsplit(url)
    path = urllib.parse.unquote(parts.path)
    return (
        parts.scheme == RELEASES_SCHEME
        and parts.netloc == RELEASES_HOST
        and path.startswith(RELEASES_PATH_PREFIX)
        and PARENT_SEGMENT not in path.split("/")
    )


def find_newer_release(current: str, release: Release | None) -> Release | None:
    """`release` when it is newer than `current`; None when it is not or either is unreadable."""
    running = parse_version(current)
    latest = parse_version(release.version) if release is not None else None
    if running is None or latest is None:
        return None
    length = max(len(running), len(latest))
    if padded(latest, length) <= padded(running, length):
        return None
    return release


def padded(version: tuple[int, ...], length: int) -> tuple[int, ...]:
    return version + (0,) * (length - len(version))
