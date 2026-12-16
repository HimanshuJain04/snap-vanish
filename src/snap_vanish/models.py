import hashlib
import http.client
import logging
import shutil
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from snap_vanish.errors import SetupError
from snap_vanish.paths import is_packaged, models_directory

logger = logging.getLogger(__name__)

MODELS_DIRECTORY = models_directory()
MODEL_BASE_URL = "https://storage.googleapis.com/mediapipe-models"
DOWNLOAD_TIMEOUT_SECONDS = 30
HASH_CHUNK_BYTES = 1024 * 1024
PARTIAL_SUFFIX = ".part"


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

SELFIE_MULTICLASS_SEGMENTER = ModelSpec(
    filename="selfie_multiclass_256x256.tflite",
    url=f"{MODEL_BASE_URL}/image_segmenter/selfie_multiclass_256x256/float32/1/selfie_multiclass_256x256.tflite",
    sha256="c6748b1253a99067ef71f7e26ca71096cd449baefa8f101900ea23016507e0e0",
)


def compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(HASH_CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(model: ModelSpec, destination: Path) -> None:
    logger.info("downloading model %s", model.url)
    try:
        with (
            urllib.request.urlopen(model.url, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response,
            destination.open("wb") as file,
        ):
            shutil.copyfileobj(response, file)
    except (OSError, http.client.HTTPException) as error:
        destination.unlink(missing_ok=True)
        raise SetupError(
            f"could not download {model.filename} from {model.url} into {destination.parent}: "
            f"{error}. Check your network and that the folder is writable, then run again."
        ) from error


def ensure_model(model: ModelSpec, directory: Path = MODELS_DIRECTORY) -> Path:
    """Path to a checksum-verified copy of `model`, downloaded on demand; SetupError on failure."""
    target = directory / model.filename
    is_present = target.exists()
    if is_present and compute_sha256(target) == model.sha256:
        return target
    if is_packaged():
        raise SetupError(
            f"{model.filename} is missing or damaged in snap-vanish.app. Download the app again "
            "and reinstall it."
        )
    if is_present:
        logger.warning("model %s fails its checksum, downloading it again", target)
        target.unlink()

    directory.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f"{target.name}{PARTIAL_SUFFIX}")
    download(model, partial)

    actual_sha256 = compute_sha256(partial)
    if actual_sha256 != model.sha256:
        partial.unlink()
        raise SetupError(
            f"checksum mismatch for {model.filename}: expected {model.sha256}, got "
            f"{actual_sha256}. The download was corrupted or replaced; run again."
        )

    partial.rename(target)
    return target


APP_MODELS = (HAND_LANDMARKER, SELFIE_MULTICLASS_SEGMENTER)


def ensure_app_models(directory: Path = MODELS_DIRECTORY) -> list[Path]:
    """Checksum-verified copies of every model the app loads, for bundling into the .app."""
    return [ensure_model(model, directory) for model in APP_MODELS]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    for path in ensure_app_models():
        logger.info("ready: %s", path)
