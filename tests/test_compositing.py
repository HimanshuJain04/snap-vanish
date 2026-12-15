from pathlib import Path

import cv2
import numpy as np
import pytest

from snap_vanish.compositing import (
    BUNDLED_BACKGROUND_PATH,
    composite,
    cover_resize,
    default_background_path,
    load_background,
    refine_mask,
)
from snap_vanish.errors import SetupError

WIDTH = 64
HEIGHT = 36
FRAME_COLOR = (200, 100, 50)
BACKGROUND_COLOR = (0, 50, 250)


def solid(color: tuple[int, int, int], height: int = HEIGHT, width: int = WIDTH) -> np.ndarray:
    return np.full((height, width, 3), color, dtype=np.uint8)


def test_composite_full_mask_returns_frame() -> None:
    mask = np.ones((HEIGHT, WIDTH), dtype=np.float32)

    result = composite(solid(FRAME_COLOR), mask, solid(BACKGROUND_COLOR))

    np.testing.assert_array_equal(result, solid(FRAME_COLOR))


def test_composite_empty_mask_returns_background() -> None:
    mask = np.zeros((HEIGHT, WIDTH), dtype=np.float32)

    result = composite(solid(FRAME_COLOR), mask, solid(BACKGROUND_COLOR))

    np.testing.assert_array_equal(result, solid(BACKGROUND_COLOR))


def test_composite_half_mask_averages() -> None:
    mask = np.full((HEIGHT, WIDTH), 0.5, dtype=np.float32)

    result = composite(solid(FRAME_COLOR), mask, solid(BACKGROUND_COLOR))

    np.testing.assert_allclose(result[0, 0], [100, 75, 150], atol=1)


def test_default_background_is_bundled_clouds_without_local_file(tmp_path: Path) -> None:
    assert default_background_path(tmp_path / "default.png") == BUNDLED_BACKGROUND_PATH
    assert load_background(BUNDLED_BACKGROUND_PATH, 1280, 720).shape == (720, 1280, 3)


def test_default_background_prefers_local_file(tmp_path: Path) -> None:
    local = tmp_path / "default.png"
    cv2.imwrite(str(local), solid(BACKGROUND_COLOR))

    assert default_background_path(local) == local


def test_load_background_none_loads_a_picture() -> None:
    assert load_background(None, WIDTH, HEIGHT).shape == (HEIGHT, WIDTH, 3)


def test_load_background_cover_crops_portrait_image(tmp_path: Path) -> None:
    portrait = solid((255, 0, 0), height=800, width=400)
    portrait[350:450] = (0, 0, 255)
    path = tmp_path / "portrait.png"
    cv2.imwrite(str(path), portrait)

    background = load_background(path, width=1280, height=720)

    assert background.shape == (720, 1280, 3)
    assert tuple(background[360, 640]) == (0, 0, 255)
    assert tuple(background[0, 640]) == (255, 0, 0)
    assert tuple(background[100, 640]) == (255, 0, 0)


def test_load_background_undecodable_file_suggests_jpeg_or_png(tmp_path: Path) -> None:
    path = tmp_path / "photo.heic"
    path.write_text("hello", encoding="utf-8")

    with pytest.raises(SetupError, match=r"photo\.heic.*JPEG or PNG"):
        load_background(path, WIDTH, HEIGHT)


def test_load_background_missing_file_says_so(tmp_path: Path) -> None:
    with pytest.raises(SetupError, match="no file at"):
        load_background(tmp_path / "missing.png", WIDTH, HEIGHT)


def test_cover_resize_leaves_matching_size_untouched() -> None:
    frame = solid(FRAME_COLOR)

    assert cover_resize(frame, WIDTH, HEIGHT) is frame


def test_cover_resize_crops_4_by_3_camera_to_16_by_9() -> None:
    frame = solid(FRAME_COLOR, height=480, width=640)
    frame[:30] = BACKGROUND_COLOR
    frame[-30:] = BACKGROUND_COLOR

    resized = cover_resize(frame, 1280, 720)

    assert resized.shape == (720, 1280, 3)
    assert tuple(resized[0, 640]) == FRAME_COLOR
    assert tuple(resized[-1, 640]) == FRAME_COLOR


def test_cover_resize_upscale_blends_edges() -> None:
    frame = solid(FRAME_COLOR, height=360, width=640)
    frame[:, 320:] = BACKGROUND_COLOR

    resized = cover_resize(frame, 1280, 720)

    edge_row = resized[360, 636:644].astype(int)
    assert len({tuple(pixel) for pixel in edge_row}) > 2


def test_refine_mask_makes_confident_areas_solid() -> None:
    mask = np.zeros((HEIGHT, WIDTH), dtype=np.float32)
    mask[:, : WIDTH // 2] = 0.75
    mask[:, WIDTH // 2 :] = 0.25

    refined = refine_mask(mask, solid(FRAME_COLOR))

    assert float(refined[HEIGHT // 2, 2]) == pytest.approx(1.0)
    assert float(refined[HEIGHT // 2, WIDTH - 3]) == pytest.approx(0.0)


def test_refine_mask_ramps_smoothly_between_limits() -> None:
    frame = solid(FRAME_COLOR)
    middle = refine_mask(np.full((HEIGHT, WIDTH), 0.5, dtype=np.float32), frame)
    lower = refine_mask(np.full((HEIGHT, WIDTH), 0.4, dtype=np.float32), frame)

    assert float(middle[HEIGHT // 2, WIDTH // 2]) == pytest.approx(0.5)
    assert 0.0 < float(lower[HEIGHT // 2, WIDTH // 2]) < 0.5


def test_refine_mask_moves_a_blurry_edge_onto_the_frame_edge() -> None:
    frame = solid(BACKGROUND_COLOR)
    frame[:, :30] = FRAME_COLOR
    columns = np.arange(WIDTH, dtype=np.float32)
    blurry = np.clip((46 - columns) / 32, 0.0, 1.0)
    mask = np.tile(blurry, (HEIGHT, 1)).astype(np.float32)

    refined = refine_mask(mask, frame)[HEIGHT // 2]

    assert float(refined[27]) > 0.95
    assert float(refined[33]) < 0.05
