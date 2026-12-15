import hashlib
import logging
import shutil
import urllib.request
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

MODELS_DIRECTORY = Path(__file__).resolve().parents[2] / "models"
MODEL_BASE_URL = "https://storage.googleapis.com/mediapipe-models"


@dataclass(frozen=True)
class ModelSpec:
    filename: str
    url: str
    sha256: str


HAND_LANDMARKER = ModelSpec(
    filename="hand_landmarker.task",
    url=f"{MODEL_BASE_URL}/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task",
    sha256="fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1",
)

SELFIE_SEGMENTER = ModelSpec(
    filename="selfie_segmenter_landscape.tflite",
    url=f"{MODEL_BASE_URL}/image_segmenter/selfie_segmenter_landscape/float16/1/selfie_segmenter_landscape.tflite",
    sha256="490e9ea734313e0de10fa0cd9e3c6133e36ea4db2b7a49bde9ef019f72796b8e",
)


def compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_model(model: ModelSpec, directory: Path = MODELS_DIRECTORY) -> Path:
    """Download `model` if absent and return its path; ValueError on checksum mismatch."""
    target = directory / model.filename
    if target.exists():
        return target

    directory.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f"{target.name}.part")
    logger.info("downloading model %s", model.url)
    with urllib.request.urlopen(model.url) as response, partial.open("wb") as file:
        shutil.copyfileobj(response, file)

    actual_sha256 = compute_sha256(partial)
    if actual_sha256 != model.sha256:
        partial.unlink()
        raise ValueError(
            f"checksum mismatch for {model.filename}: expected {model.sha256}, got {actual_sha256}"
        )

    partial.rename(target)
    return target
