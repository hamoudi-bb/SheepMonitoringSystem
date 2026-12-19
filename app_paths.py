import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    RESOURCE_DIR = Path(sys._MEIPASS)

    DATA_DIR = (
        Path(os.environ.get(
            "LOCALAPPDATA",
            Path.home() / "AppData" / "Local"
        ))
        / "SheepMonitoringSystem"
    )
else:
    APP_DIR = Path(__file__).resolve().parent
    RESOURCE_DIR = APP_DIR
    DATA_DIR = APP_DIR

DATA_DIR.mkdir(parents=True, exist_ok=True)

MODELS_DIR = RESOURCE_DIR / "models"
VIDEOS_DIR = RESOURCE_DIR / "videos"

# Available variants: "512" or "640"
MODEL_VARIANT = "512"

IMAGE_SIZE = int(MODEL_VARIANT)

MODEL_PATH = (
    MODELS_DIR
    / f"yolov8m_all_finetune_{MODEL_VARIANT}_openvino_model"
)

DATABASE_PATH = DATA_DIR / "sheep_database.db"
SETTINGS_FILE = DATA_DIR / "settings.json"
SCHEDULE_FILE = DATA_DIR / "schedule.json"
