import io
import json
import urllib.error
from email.message import Message
from typing import Any

import pytest

from snap_vanish.updates import (
    DMG_ASSET_NAME,
    LATEST_RELEASE_URL,
    Release,
    fetch_latest_release,
    find_newer_release,
    parse_version,
)

PAGE_URL = "https://github.com/HimanshuJain04/snap-vanish/releases/tag/v0.3.0"
DMG_URL = "https://github.com/HimanshuJain04/snap-vanish/releases/download/v0.3.0/snap-vanish.dmg"


def release_json(tag: str = "v0.3.0", assets: list[dict[str, str]] | None = None) -> bytes:
    body: dict[str, Any] = {
        "tag_name": tag,
        "html_url": PAGE_URL,
        "assets": assets
        if assets is not None
        else [{"name": DMG_ASSET_NAME, "browser_download_url": DMG_URL}],
    }
    return json.dumps(body).encode()


class FakeResponse(io.BytesIO):
    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *arguments: object) -> None:
        self.close()


@pytest.mark.parametrize(
    ("text", "version"),
    [("v0.3.0", (0, 3, 0)), ("0.2.0", (0, 2, 0)), ("v1.10", (1, 10)), ("beta", None), ("", None)],
)
def test_parse_version(text: str, version: tuple[int, ...] | None) -> None:
    assert parse_version(text) == version


def test_fetch_reads_version_and_dmg_url() -> None:
    requests: list[Any] = []

    def opener(request: Any, timeout: float) -> FakeResponse:
        requests.append(request)
        return FakeResponse(release_json())

    release = fetch_latest_release(opener)

    assert release == Release(version="0.3.0", page_url=PAGE_URL, download_url=DMG_URL)
    assert requests[0].full_url == LATEST_RELEASE_URL
    assert requests[0].get_header("User-agent").startswith("snap-vanish/")


def test_release_without_a_dmg_links_to_its_page() -> None:
    release = fetch_latest_release(lambda request, timeout: FakeResponse(release_json(assets=[])))

    assert release is not None
    assert release.download_url == PAGE_URL


@pytest.mark.parametrize(
    "failure",
    [
        urllib.error.URLError("offline"),
        TimeoutError("slow"),
        urllib.error.HTTPError(LATEST_RELEASE_URL, 404, "Not Found", Message(), None),
    ],
)
def test_network_failure_gives_no_release_and_a_warning(
    failure: Exception, caplog: pytest.LogCaptureFixture
) -> None:
    def opener(request: Any, timeout: float) -> FakeResponse:
        raise failure

    assert fetch_latest_release(opener) is None
    assert "could not check for updates" in caplog.text


@pytest.mark.parametrize("body", [b"not json", b"[]", json.dumps({"tag_name": "beta"}).encode()])
def test_unexpected_response_gives_no_release(body: bytes) -> None:
    assert fetch_latest_release(lambda request, timeout: FakeResponse(body)) is None


@pytest.mark.parametrize(
    ("current", "latest", "is_newer"),
    [
        ("0.2.0", "0.3.0", True),
        ("0.2.0", "0.2.0", False),
        ("0.3.0", "0.2.9", False),
        ("0.2.0", "0.10.0", True),
    ],
)
def test_only_a_newer_release_is_offered(current: str, latest: str, is_newer: bool) -> None:
    release = Release(version=latest, page_url=PAGE_URL, download_url=DMG_URL)

    assert (find_newer_release(current, release) is not None) is is_newer


def test_unknown_current_version_offers_nothing() -> None:
    release = Release(version="0.3.0", page_url=PAGE_URL, download_url=DMG_URL)

    assert find_newer_release("unknown", release) is None


@pytest.mark.parametrize(
    "download_url",
    [
        "https://evil.example.com/snap-vanish.dmg",
        "http://github.com/HimanshuJain04/snap-vanish/x.dmg",
    ],
)
def test_links_outside_this_repo_releases_are_ignored(download_url: str) -> None:
    body = release_json(assets=[{"name": DMG_ASSET_NAME, "browser_download_url": download_url}])

    release = fetch_latest_release(lambda request, timeout: FakeResponse(body))

    assert release is not None
    assert release.download_url == PAGE_URL


def test_release_page_outside_this_repo_is_rejected() -> None:
    body = json.dumps({"tag_name": "v0.3.0", "html_url": "https://evil.example.com/"}).encode()

    assert fetch_latest_release(lambda request, timeout: FakeResponse(body)) is None
