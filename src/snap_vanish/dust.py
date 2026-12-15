from dataclasses import dataclass

import cv2
import numpy as np
from numpy.typing import NDArray

from snap_vanish.camera import Image
from snap_vanish.compositing import composite
from snap_vanish.segment import Mask

Floats = NDArray[np.float32]

PERSON_ABOVE = 0.5
PARTICLE_LIMIT = 60_000
FLAKE_LIFETIME_MS = 1000
EROSION_EDGE_MS = 200
NOISE_CELL_PIXELS = 24
SWEEP_WEIGHT = 0.6
FINE_NOISE_WEIGHT = 0.2
SWEEP_DIRECTION = (0.94, 0.34)
REFERENCE_HEIGHT = 720
DRIFT_VELOCITY = (70.0, -110.0)
VELOCITY_SPREAD = 45.0
LIFT_ACCELERATION = (60.0, -80.0)
SWIRL_AMPLITUDE = 18.0
SWIRL_RADIANS_PER_SECOND = 2.5
SWIRL_WAVELENGTH = 60.0
ASH_BGR = (62.0, 72.0, 86.0)
ASH_MIX = 0.45
FLAKE_OPACITY = 0.9
FADE_EXPONENT = 1.5
FLAKE_OFFSETS = ((0, 0), (1, 0), (0, 1), (1, 1))
MILLISECONDS_PER_SECOND = 1000.0


@dataclass(frozen=True)
class Flakes:
    x: Floats
    y: Floats
    velocity_x: Floats
    velocity_y: Floats
    phase: Floats
    release_ms: Floats
    color: Floats


def normalized(values: Floats, where: NDArray[np.bool_]) -> Floats:
    low, high = float(values[where].min()), float(values[where].max())
    return np.asarray((values - low) / max(high - low, 1e-6), dtype=np.float32)


def evenly_spread(order: Floats, body: NDArray[np.bool_]) -> Floats:
    """Body pixels re-ranked so release times are uniform from 0 to 1; others are 0."""
    spread = np.zeros(order.shape, dtype=np.float32)
    body_order = order[body]
    ranks = np.empty(body_order.size, dtype=np.float32)
    ranks[np.argsort(body_order)] = np.arange(body_order.size, dtype=np.float32)
    spread[body] = ranks / max(body_order.size - 1, 1)
    return spread


def release_order(mask_shape: tuple[int, int], body: NDArray[np.bool_], seed: int | None) -> Floats:
    """Per pixel 0 (first to break off) to 1 (last): a diagonal sweep roughened by noise."""
    height, width = mask_shape
    random = np.random.default_rng(seed)
    rows, columns = np.mgrid[0:height, 0:width].astype(np.float32)
    sweep = normalized(columns * SWEEP_DIRECTION[0] + rows * SWEEP_DIRECTION[1], body)
    coarse_shape = (height // NOISE_CELL_PIXELS + 2, width // NOISE_CELL_PIXELS + 2)
    coarse = cv2.resize(
        random.random(coarse_shape, dtype=np.float32),
        (width, height),
        interpolation=cv2.INTER_LINEAR,
    )
    fine = random.random((height, width), dtype=np.float32)
    noise = (1 - FINE_NOISE_WEIGHT) * coarse + FINE_NOISE_WEIGHT * fine
    order = SWEEP_WEIGHT * sweep + (1 - SWEEP_WEIGHT) * noise
    return evenly_spread(np.asarray(order, dtype=np.float32), body)


def sample_flakes(
    frame: Image, body: NDArray[np.bool_], release_ms: Floats, seed: int | None
) -> Flakes:
    random = np.random.default_rng(None if seed is None else seed + 1)
    rows, columns = np.nonzero(body)
    count = min(PARTICLE_LIMIT, rows.size)
    picked = random.choice(rows.size, size=count, replace=False)
    rows, columns = rows[picked], columns[picked]
    scale = frame.shape[0] / REFERENCE_HEIGHT
    ash = np.asarray(ASH_BGR, dtype=np.float32)
    color = frame[rows, columns].astype(np.float32) * (1 - ASH_MIX) + ash * ASH_MIX

    def spread(center: float) -> Floats:
        return np.asarray(
            (center + random.normal(0.0, VELOCITY_SPREAD, count)) * scale, dtype=np.float32
        )

    return Flakes(
        x=columns.astype(np.float32),
        y=rows.astype(np.float32),
        velocity_x=spread(DRIFT_VELOCITY[0]),
        velocity_y=spread(DRIFT_VELOCITY[1]),
        phase=random.uniform(0, 2 * np.pi, count).astype(np.float32),
        release_ms=release_ms[rows, columns],
        color=color,
    )


@dataclass(frozen=True)
class Dust:
    """A frozen cutout that erodes into drifting ash over `dissolve_ms` and is gone by its end."""

    frame: Image
    mask: Mask
    release_ms: Floats
    flakes: Flakes

    @classmethod
    def from_cutout(
        cls, frame: Image, mask: Mask, dissolve_ms: int, seed: int | None = None
    ) -> "Dust":
        body = mask > PERSON_ABOVE
        release_span_ms = max(0, dissolve_ms - FLAKE_LIFETIME_MS - EROSION_EDGE_MS)
        release_ms = np.zeros(mask.shape, dtype=np.float32)
        if body.any():
            release_ms = release_order(mask.shape, body, seed) * release_span_ms
        return cls(
            frame=frame.copy(),
            mask=np.where(body, mask, 0.0).astype(np.float32),
            release_ms=release_ms,
            flakes=sample_flakes(frame, body, release_ms, seed),
        )

    def render(self, background: Image, elapsed_ms: int) -> Image:
        fading = self.release_ms + EROSION_EDGE_MS - elapsed_ms
        remaining = np.clip(fading / EROSION_EDGE_MS, 0.0, 1.0)
        output = composite(self.frame, (self.mask * remaining).astype(np.float32), background)
        self._draw_flakes(output, elapsed_ms)
        return output

    def _draw_flakes(self, output: Image, elapsed_ms: int) -> None:
        flakes = self.flakes
        age_ms = elapsed_ms - flakes.release_ms
        alive = (age_ms >= 0) & (age_ms < FLAKE_LIFETIME_MS)
        if not alive.any():
            return
        age = age_ms[alive] / MILLISECONDS_PER_SECOND
        scale = output.shape[0] / REFERENCE_HEIGHT
        start_x, start_y = flakes.x[alive], flakes.y[alive]
        swirl = SWIRL_AMPLITUDE * scale * age
        turn = SWIRL_RADIANS_PER_SECOND * age + flakes.phase[alive]
        x = (
            start_x
            + flakes.velocity_x[alive] * age
            + 0.5 * LIFT_ACCELERATION[0] * scale * age**2
            + swirl * np.sin(start_y / SWIRL_WAVELENGTH + turn)
        )
        y = (
            start_y
            + flakes.velocity_y[alive] * age
            + 0.5 * LIFT_ACCELERATION[1] * scale * age**2
            + swirl * np.cos(start_x / SWIRL_WAVELENGTH + turn)
        )
        fade = (1 - age_ms[alive] / FLAKE_LIFETIME_MS) ** FADE_EXPONENT
        opacity = np.asarray(FLAKE_OPACITY * fade, dtype=np.float32)
        splat(output, x, y, opacity, flakes.color[alive])


def splat(output: Image, x: Floats, y: Floats, opacity: Floats, color: Floats) -> None:
    """Blend 2x2 flakes into `output` in place; overlapping flakes add up to full cover."""
    height, width = output.shape[:2]
    columns = np.concatenate([x.astype(np.int32) + dx for dx, _ in FLAKE_OFFSETS])
    rows = np.concatenate([y.astype(np.int32) + dy for _, dy in FLAKE_OFFSETS])
    weights = np.tile(opacity, len(FLAKE_OFFSETS))
    colors = np.tile(color, (len(FLAKE_OFFSETS), 1))
    inside = (columns >= 0) & (columns < width) & (rows >= 0) & (rows < height)
    pixel = rows[inside] * width + columns[inside]
    weights, colors = weights[inside], colors[inside]
    touched, slot = np.unique(pixel, return_inverse=True)
    cover = np.bincount(slot, weights=weights)
    painted = (
        np.stack(
            [np.bincount(slot, weights=weights * colors[:, channel]) for channel in range(3)],
            axis=1,
        )
        / cover[:, np.newaxis]
    )
    cover = np.minimum(cover, 1.0)[:, np.newaxis]
    flat = output.reshape(-1, 3)
    flat[touched] = np.rint(flat[touched] * (1 - cover) + painted * cover).astype(np.uint8)
