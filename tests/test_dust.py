import numpy as np

from snap_vanish.compositing import composite
from snap_vanish.dust import Dust

WIDTH = 320
HEIGHT = 180
DISSOLVE_MS = 3000
BODY_COLOR = (40, 160, 220)
BACKGROUND_COLOR = (200, 120, 60)
BODY_TOP = 60
BODY_SLICE = (slice(BODY_TOP, 170), slice(120, 200))


def scene() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    frame = np.full((HEIGHT, WIDTH, 3), (90, 90, 90), dtype=np.uint8)
    frame[BODY_SLICE] = BODY_COLOR
    mask = np.zeros((HEIGHT, WIDTH), dtype=np.float32)
    mask[BODY_SLICE] = 1.0
    background = np.full((HEIGHT, WIDTH, 3), BACKGROUND_COLOR, dtype=np.uint8)
    return frame, mask, background


def body_pixels_left(rendered: np.ndarray) -> int:
    return int(np.all(rendered[BODY_SLICE] == BODY_COLOR, axis=-1).sum())


def test_start_shows_the_frozen_cutout() -> None:
    frame, mask, background = scene()

    rendered = Dust.from_cutout(frame, mask, DISSOLVE_MS, seed=1).render(background, 0)

    difference = np.abs(rendered.astype(int) - composite(frame, mask, background).astype(int))
    assert float(difference.mean()) < 1.0


def test_soft_cutout_edge_does_not_pop_on_the_snap_frame() -> None:
    frame, mask, background = scene()
    edge = (BODY_SLICE[0], slice(200, 205))
    frame[edge] = BODY_COLOR
    mask[edge] = 0.4

    rendered = Dust.from_cutout(frame, mask, DISSOLVE_MS, seed=1).render(background, 0)

    live = composite(frame, mask, background)
    difference = np.abs(rendered[edge].astype(int) - live[edge].astype(int))
    assert float(difference.mean()) < 2.0


def test_frozen_body_ignores_later_camera_frames() -> None:
    frame, mask, background = scene()
    dust = Dust.from_cutout(frame, mask, DISSOLVE_MS, seed=1)
    before = dust.render(background, 500)

    frame[:] = 0
    mask[:] = 0.0

    np.testing.assert_array_equal(dust.render(background, 500), before)


def test_body_erodes_away_during_the_dissolve() -> None:
    frame, mask, background = scene()
    dust = Dust.from_cutout(frame, mask, DISSOLVE_MS, seed=1)

    left = [body_pixels_left(dust.render(background, ms)) for ms in (0, 600, 1200, 2000)]

    assert left[0] > left[1] > left[2] > left[3] == 0


def test_dust_drifts_above_the_body() -> None:
    frame, mask, background = scene()

    rendered = Dust.from_cutout(frame, mask, DISSOLVE_MS, seed=1).render(background, 1500)

    above_body = rendered[: BODY_TOP - 5]
    assert np.any(np.any(above_body != BACKGROUND_COLOR, axis=-1))


def test_end_of_dissolve_shows_only_background() -> None:
    frame, mask, background = scene()

    dust = Dust.from_cutout(frame, mask, DISSOLVE_MS, seed=1)

    rendered = dust.render(background, DISSOLVE_MS - 1)

    np.testing.assert_array_equal(rendered, background)


def test_empty_mask_renders_background() -> None:
    frame, mask, background = scene()
    mask[:] = 0.0

    rendered = Dust.from_cutout(frame, mask, DISSOLVE_MS, seed=1).render(background, 100)

    np.testing.assert_array_equal(rendered, background)
