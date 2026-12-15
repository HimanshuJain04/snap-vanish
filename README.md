# snap-vanish
Snap your fingers on camera and turn to dust in Meet, Zoom, Teams or Discord

Work in progress. Right now the repo has the snap test: a camera window that draws your hand landmarks and flashes SNAP when it sees a finger snap. The cutout, the dust effect and the virtual camera come next.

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

## Development

```sh
uv run pytest
uv run ruff check && uv run ruff format --check
uv run mypy
```
