import io
import json
import urllib.error
from email.message import Message
from typing import Any

import pytest

from snap_vanish.updates import (
    DMG_ASSET_NAME,
    LATEST_RELEASE_URL,
    UNKNOWN_VERSION,
    CheckProblem,
    Release,
    current_version,
    fetch_latest_release,
    find_newer_release,
    is_release_link,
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

    result = fetch_latest_release(opener)

    assert result.release == Release(version="0.3.0", page_url=PAGE_URL, download_url=DMG_URL)
    assert result.problem is None
    assert requests[0].full_url == LATEST_RELEASE_URL
    assert requests[0].get_header("User-agent").startswith("snap-vanish/")


def test_release_without_a_dmg_links_to_its_page() -> None:
    result = fetch_latest_release(lambda request, timeout: FakeResponse(release_json(assets=[])))

    assert result.release is not None
    assert result.release.download_url == PAGE_URL


@pytest.mark.parametrize(
    ("failure", "problem"),
    [
        (urllib.error.URLError("offline"), CheckProblem.NETWORK),
        (TimeoutError("slow"), CheckProblem.NETWORK),
        (
            urllib.error.HTTPError(LATEST_RELEASE_URL, 403, "rate limited", Message(), None),
            CheckProblem.SERVICE,
        ),
        (
            urllib.error.HTTPError(LATEST_RELEASE_URL, 404, "Not Found", Message(), None),
            CheckProblem.SERVICE,
        ),
    ],
)
def test_a_failed_request_names_its_problem_and_warns(
    failure: Exception, problem: CheckProblem, caplog: pytest.LogCaptureFixture
) -> None:
    def opener(request: Any, timeout: float) -> FakeResponse:
        raise failure

    result = fetch_latest_release(opener)

    assert result.release is None
    assert result.problem is problem
    assert "could not check for updates" in caplog.text


@pytest.mark.parametrize(
    "body",
    [b"not json", b"[]", release_json(tag="v0.3.0rc1"), release_json(tag="beta")],
)
def test_an_unreadable_release_is_its_own_problem_and_warns(
    body: bytes, caplog: pytest.LogCaptureFixture
) -> None:
    result = fetch_latest_release(lambda request, timeout: FakeResponse(body))

    assert result.release is None
    assert result.problem is CheckProblem.UNREADABLE
    assert "could not read the latest release" in caplog.text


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

    result = fetch_latest_release(lambda request, timeout: FakeResponse(body))

    assert result.release is not None
    assert result.release.download_url == PAGE_URL


def test_release_page_outside_this_repo_is_rejected() -> None:
    body = json.dumps({"tag_name": "v0.3.0", "html_url": "https://evil.example.com/"}).encode()

    assert fetch_latest_release(lambda request, timeout: FakeResponse(body)).release is None


@pytest.mark.parametrize(
    ("url", "is_trusted"),
    [
        (DMG_URL, True),
        (
            "https://github.com/HimanshuJain04/snap-vanish/releases/../../../evil/x/releases/a.dmg",
            False,
        ),
        ("https://GITHUB.com/HimanshuJain04/snap-vanish/releases/tag/v1", False),
        ("https://github.com.evil.example/HimanshuJain04/snap-vanish/releases/a.dmg", False),
        ("https://github.com/HimanshuJain04/snap-vanish-evil/releases/a.dmg", False),
    ],
)
def test_release_links_are_checked_by_their_parts(url: str, is_trusted: bool) -> None:
    assert is_release_link(url) is is_trusted


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/HimanshuJain04/snap-vanish/releases/%2e%2e/%2e%2e/%2e%2e/evil/a.dmg",
        "https://github.com/HimanshuJain04/snap-vanish/releases/%2E%2E/x",
    ],
)
def test_encoded_parent_segments_are_refused(url: str) -> None:
    assert is_release_link(url) is False


def test_a_metadata_error_degrades_to_an_unknown_version(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(name: str) -> str:
        raise ValueError("bad metadata")

    monkeypatch.setattr("snap_vanish.updates.metadata.version", broken)

    assert current_version() == UNKNOWN_VERSION
