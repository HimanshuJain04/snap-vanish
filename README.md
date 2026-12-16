# snap-vanish
Snap your fingers on camera and turn to dust in Meet, Zoom, Teams or Discord

Work in progress. Right now the repo has two parts. The snap test is a camera window that draws your hand landmarks and flashes SNAP when it sees a finger snap. `snap-vanish` cuts you out over a background picture and sends that video to the OBS Virtual Camera, so meeting apps can use it. The dust effect comes next.

## Setup

macOS on Apple Silicon, [uv](https://docs.astral.sh/uv/) installed (`brew install uv`).

```sh
uv sync
```

The first run downloads two MediaPipe models (about 8 MB) into `models/` and checks their SHA-256.

The first time a terminal opens the camera, macOS asks for camera permission. If you said no before, turn it on for your terminal app in System Settings > Privacy & Security > Camera.

## Snap test

```sh
uv run snap-test
```

Snap with either hand. The window shows each hand's phase (`idle`, `touching`, `released`) and `gap`, the distance from thumb tip to middle fingertip in hand sizes. A snap needs the thumb and middle finger touching for a moment, then the two flying apart while the middle finger drops fast toward the base of the thumb. The exact limits live in `SnapThresholds` in `src/snap_vanish/snap.py`. `r` resets the counter, `q` or Esc quits. Use `--camera 1` for a second camera.

### Recording gestures for tuning

Recordings store only the 21 hand landmarks per frame, no video. Snap a known number of times, or do a non-snap gesture with `--expect 0`, then quit with `q`. The file is kept only on a `q` or Esc quit; Ctrl+C or a camera dropout discards it. An existing file is never overwritten.

```sh
uv run snap-test --record tests/recordings/snap_1.jsonl --expect 10
uv run snap-test --record tests/recordings/wave_1.jsonl --expect 0
```

Replay recordings through the detector without a camera. It exits non-zero if any count is off:

```sh
uv run snap-test --replay tests/recordings/*.jsonl
```

Every file in `tests/recordings/` also runs as a test case in `uv run pytest`.

## Cutout on the virtual camera

One-time setup:

1. Install [OBS](https://obsproject.com/) 30 or later (`brew install --cask obs`).
2. Open OBS, click Start Virtual Camera, then Stop Virtual Camera, and quit OBS. macOS may ask you to allow a system extension in System Settings.
3. In each meeting app (Google Meet, Zoom, Microsoft Teams, Discord), choose "OBS Virtual Camera" as the camera and turn off background blur and background replacement. snap-vanish draws the background itself.

Then run:

```sh
uv run snap-vanish --background ~/Pictures/office.jpg
```

Without `--background`, snap-vanish uses `backgrounds/default.png` if you put a picture there (the folder is git-ignored, so your own picture stays on your machine), and otherwise a sky with drawn clouds. The first run downloads MediaPipe's multiclass selfie segmentation model (16 MB) into `models/`. The preview window is mirrored and shows hand landmarks and fps; `d` hides that overlay and `q` quits. The virtual camera always gets the plain, unmirrored picture. `--no-virtual-camera` runs the preview alone, without OBS. Quit OBS before starting snap-vanish, and don't click Start Virtual Camera in OBS while it runs, or OBS takes over the camera feed.

## Vanishing

Snap your fingers, or press space in the preview window, and your frozen cutout breaks into drifting dust over 3 seconds. The background shows for 5 seconds, then you fade back in over half a second. Snaps are ignored while this runs and for 2 seconds after you are back. The preview shows the current state (live, dissolving, gone, returning) at the top left.

## Settings and profiles

Copy `config.example.toml` to `config.toml` (git-ignored) and edit it. Every setting is optional:

- `gone_seconds`, `dissolve_seconds` and `return_seconds` set how long you stay gone, how long the dust takes and how long you take to fade back in.
- `[camera]` sets the camera `index` and the `width` and `height` of the picture sent to OBS.
- `[profiles]` gives each meeting app (`meet`, `teams`, `discord`, `zoom`) its own background picture. A relative path is relative to the config file. A profile without a picture uses the default background.
- `active_profile` is the profile to start with.
- `send_on_launch` (desktop app only) starts sending to the virtual camera when the app opens.

The desktop app saves your changes back to `config.toml`. Saving drops comments and writes every picture path in full.

Pick a profile with `--profile zoom`, or press `1` to `4` in the preview window (meet, teams, discord, zoom). snap-vanish starts with the last profile you used, saved in `last_profile`. `--background` and `--camera` override the config for one run. A mistake in `config.toml` stops snap-vanish with a message naming the setting. A profile picture that is missing or unreadable only logs a warning, and that profile uses the default background.

## Development

```sh
uv run pytest
uv run ruff check && uv run ruff format --check
uv run mypy
```
