from pathlib import Path

import pytest

from snap_vanish.errors import SetupError
from snap_vanish.paths import PROJECT_ROOT
from snap_vanish.settings import (
    PROFILE_NAMES,
    PROFILE_TITLES,
    Settings,
    choose_profile,
    load_settings,
    save_last_profile,
    save_settings,
)
from snap_vanish.timeline import EffectTimings


def write_config(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_missing_config_gives_defaults(tmp_path: Path) -> None:
    settings = load_settings(tmp_path / "config.toml")

    assert settings == Settings()
    assert settings.timings == EffectTimings()
    assert (settings.width, settings.height) == (1280, 720)
    assert settings.active_profile == "meet"


def test_full_config_is_read(tmp_path: Path) -> None:
    path = write_config(
        tmp_path,
        """
gone_seconds = 4
dissolve_seconds = 2.5
active_profile = "zoom"

[camera]
index = 1
width = 1920
height = 1080

[profiles]
meet = "~/Pictures/office.jpg"
zoom = "pictures/beach.png"
""",
    )

    settings = load_settings(path)

    assert settings.timings == EffectTimings(dissolve_ms=2500, gone_ms=4000)
    assert (settings.camera_index, settings.width, settings.height) == (1, 1920, 1080)
    assert settings.active_profile == "zoom"
    assert settings.backgrounds == {
        "meet": Path("~/Pictures/office.jpg").expanduser(),
        "zoom": tmp_path / "pictures" / "beach.png",
    }


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("gone_secs = 4", "gone_secs"),
        ("gone_seconds = -1", "gone_seconds"),
        ("gone_seconds = true", "gone_seconds"),
        ('dissolve_seconds = "3"', "dissolve_seconds"),
        ('active_profile = "skype"', "active_profile"),
        ("[camera]\nindex = -1", "index"),
        ("[camera]\nwidth = 0", "width"),
        ('[camera]\nheight = "720"', "height"),
        ("[camera]\nfps = 60", "fps"),
        ('[profiles]\nskype = "a.png"', "skype"),
        ("[profiles]\nmeet = 3", "meet"),
        ("camera = 1", "camera"),
        ("gone_seconds = ", "config.toml"),
        ("gone_seconds = 0.01", "gone_seconds"),
        ("gone_seconds = 99999999999999999999999999999999999", "gone_seconds"),
        ("dissolve_seconds = nan", "dissolve_seconds"),
        ("dissolve_seconds = inf", "dissolve_seconds"),
        ("[camera]\nwidth = 19200", "width"),
        ("[camera]\nindex = 1000", "index"),
        ("return_seconds = 0", "return_seconds"),
        ('send_on_launch = "yes"', "send_on_launch"),
        ("send_on_launch = 1", "send_on_launch"),
    ],
)
def test_bad_config_names_the_problem(tmp_path: Path, text: str, message: str) -> None:
    path = write_config(tmp_path, text)

    with pytest.raises(SetupError, match=message):
        load_settings(path)


def test_profile_flag_wins(tmp_path: Path) -> None:
    last_profile = tmp_path / "last_profile"
    save_last_profile(last_profile, "teams")

    assert choose_profile("discord", Settings(active_profile="zoom"), last_profile) == "discord"


def test_last_used_profile_beats_config(tmp_path: Path) -> None:
    last_profile = tmp_path / "last_profile"
    save_last_profile(last_profile, "teams")

    assert choose_profile(None, Settings(active_profile="zoom"), last_profile) == "teams"


def test_config_profile_used_without_history(tmp_path: Path) -> None:
    assert choose_profile(None, Settings(active_profile="zoom"), tmp_path / "missing") == "zoom"


def test_unknown_last_profile_is_ignored(tmp_path: Path) -> None:
    last_profile = tmp_path / "last_profile"
    last_profile.write_text("skype\n", encoding="utf-8")

    assert choose_profile(None, Settings(active_profile="zoom"), last_profile) == "zoom"


def test_profiles_are_the_four_meeting_apps_in_key_order() -> None:
    assert PROFILE_NAMES == ("meet", "teams", "discord", "zoom")


def test_committed_example_config_is_valid() -> None:
    example = PROJECT_ROOT / "config.example.toml"

    settings = load_settings(example)

    assert settings.timings == EffectTimings()
    assert set(settings.backgrounds) == set(PROFILE_NAMES)


def test_unreadable_last_profile_is_ignored(tmp_path: Path) -> None:
    last_profile = tmp_path / "last_profile"
    last_profile.write_bytes(b"\xff\xfe")

    assert choose_profile(None, Settings(active_profile="zoom"), last_profile) == "zoom"


def test_save_then_load_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    original = Settings(
        timings=EffectTimings(dissolve_ms=2500, gone_ms=7000, return_ms=800),
        camera_index=2,
        width=1920,
        height=1080,
        backgrounds={"meet": tmp_path / "office.png", "zoom": tmp_path / "beach.jpg"},
        active_profile="zoom",
        should_send_on_launch=False,
    )

    save_settings(original, path)

    assert load_settings(path) == original


def test_return_seconds_sets_return_ms(tmp_path: Path) -> None:
    path = write_config(tmp_path, "return_seconds = 0.8")

    assert load_settings(path).timings.return_ms == 800


def test_send_on_launch_defaults_to_on(tmp_path: Path) -> None:
    assert load_settings(tmp_path / "config.toml").should_send_on_launch is True


@pytest.mark.parametrize(
    "settings",
    [
        Settings(timings=EffectTimings(return_ms=50)),
        Settings(width=5000),
        Settings(camera_index=100),
        Settings(active_profile="skype"),
    ],
)
def test_save_refuses_settings_the_next_launch_would_reject(
    tmp_path: Path, settings: Settings
) -> None:
    path = write_config(tmp_path, "gone_seconds = 4\n")

    with pytest.raises(SetupError, match="config.toml"):
        save_settings(settings, path)
    assert path.read_text(encoding="utf-8") == "gone_seconds = 4\n"
    assert list(tmp_path.iterdir()) == [path]


def test_save_creates_the_data_folder(tmp_path: Path) -> None:
    path = tmp_path / "Application Support" / "snap-vanish" / "config.toml"

    save_settings(Settings(), path)

    assert load_settings(path) == Settings()


def test_save_leaves_old_file_when_write_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = write_config(tmp_path, "gone_seconds = 4\n")

    def fail_replace(source: object, target: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("snap_vanish.settings.os.replace", fail_replace)

    with pytest.raises(SetupError, match="config.toml"):
        save_settings(Settings(), path)
    assert path.read_text(encoding="utf-8") == "gone_seconds = 4\n"
    assert list(tmp_path.iterdir()) == [path]


def test_last_profile_is_saved_into_a_missing_folder(tmp_path: Path) -> None:
    path = tmp_path / "Application Support" / "snap-vanish" / "last_profile"

    save_last_profile(path, "zoom")

    assert choose_profile(None, Settings(), path) == "zoom"


def test_every_profile_has_a_title() -> None:
    assert set(PROFILE_TITLES) == set(PROFILE_NAMES)
