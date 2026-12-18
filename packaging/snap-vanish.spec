import tomllib
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, copy_metadata

from snap_vanish.models import APP_MODELS, MODELS_DIRECTORY
from snap_vanish.paths import MODELS_FOLDER_NAME

PACKAGING = Path(SPECPATH)
ROOT = PACKAGING.parent
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
BUNDLE_IDENTIFIER = "io.github.himanshujain04.snapvanish"
CAMERA_USAGE = "snap-vanish needs the camera to see your hand and cut you out of the background."
MINIMUM_MACOS = "15.0"
UNUSED_QT_PARTS = (
    "QtWebEngine",
    "QtWebChannel",
    "QtWebView",
    "Qt3D",
    "QtQuick3D",
    "QtPdf",
    "QtTextToSpeech",
    "QtCharts",
    "QtDataVisualization",
    "QtGraphs",
    "QtLocation",
    "QtPositioning",
    "QtSensors",
    "QtRemoteObjects",
    "QtScxml",
    "QtVirtualKeyboard",
    "QtQuickControls2FluentWinUI3",
    "QtQuickControls2Material",
    "QtQuickControls2Universal",
    "QtQuickControls2Imagine",
    "QtDesigner",
    "QtHelp",
    "VirtualKeyboard",
    "virtualkeyboard",
    "Scene2D",
    "Scene3D",
    "QtQuick/Pdf",
    "libqpdf",
    "quick3dprofiler",
    "Controls/Material",
    "Controls/Universal",
    "Controls/Imagine",
    "Controls/FluentWinUI3",
)


def is_used(entry):
    return not any(part in entry[0] for part in UNUSED_QT_PARTS)


datas = collect_data_files("snap_vanish")
model_files = [MODELS_DIRECTORY / model.filename for model in APP_MODELS]
missing_models = [str(path) for path in model_files if not path.is_file()]
if missing_models:
    raise SystemExit(f"missing models, run `uv run python -m snap_vanish.models`: {missing_models}")
datas += [(str(path), MODELS_FOLDER_NAME) for path in model_files]
datas += collect_data_files("mediapipe")
datas += collect_data_files("certifi")
datas += copy_metadata("snap-vanish")

analysis = Analysis(
    [str(PACKAGING / "launch.py")],
    pathex=[str(ROOT / "src")],
    datas=datas,
    hiddenimports=["PySide6.QtMultimedia", "PySide6.QtQuickControls2"],
    excludes=["tkinter"],
)
analysis.binaries = [entry for entry in analysis.binaries if is_used(entry)]
analysis.datas = [entry for entry in analysis.datas if is_used(entry)]
python_archive = PYZ(analysis.pure)
executable = EXE(
    python_archive,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="snap-vanish",
    console=False,
    target_arch="arm64",
)
collected = COLLECT(executable, analysis.binaries, analysis.datas, name="snap-vanish")
app = BUNDLE(
    collected,
    name="snap-vanish.app",
    icon=str(PACKAGING / "icon.icns"),
    bundle_identifier=BUNDLE_IDENTIFIER,
    version=VERSION,
    info_plist={
        "CFBundleVersion": VERSION,
        "CFBundleDisplayName": "snap-vanish",
        "NSCameraUsageDescription": CAMERA_USAGE,
        "NSPrincipalClass": "NSApplication",
        "NSHighResolutionCapable": True,
        "LSMinimumSystemVersion": MINIMUM_MACOS,
    },
)
