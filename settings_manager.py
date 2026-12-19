import json
from pathlib import Path

from app_paths import SETTINGS_FILE, VIDEOS_DIR

DEFAULT_SETTINGS = {
    "source_type": "live",
    "stream_url": "",
    "video_name": ""
}

ALLOWED_VIDEO_EXTENSIONS = {
    ".mp4",
    ".avi",
    ".mov",
    ".mkv"
}


def _write_settings_file(settings):
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)

    temporary_file = SETTINGS_FILE.with_suffix(".tmp")

    with open(temporary_file, "w", encoding="utf-8") as file:
        json.dump(settings, file, indent=4, ensure_ascii=False)

    temporary_file.replace(SETTINGS_FILE)


def load_settings():
    if not SETTINGS_FILE.exists():
        _write_settings_file(DEFAULT_SETTINGS)
        return DEFAULT_SETTINGS.copy()

    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as file:
            settings = json.load(file)

        result = DEFAULT_SETTINGS.copy()
        result.update(settings)

        if result["source_type"] not in ["live", "video"]:
            result["source_type"] = "live"

        return result

    except (json.JSONDecodeError, OSError, TypeError):
        _write_settings_file(DEFAULT_SETTINGS)
        return DEFAULT_SETTINGS.copy()


def save_settings(settings):
    current = DEFAULT_SETTINGS.copy()
    current.update(settings)

    if current["source_type"] not in ["live", "video"]:
        raise ValueError("Invalid source type.")

    current["stream_url"] = str(current["stream_url"]).strip()
    current["video_name"] = str(current["video_name"]).strip()

    if current["source_type"] == "live":
        if not current["stream_url"]:
            raise ValueError("Camera stream URL is required.")

        if not current["stream_url"].lower().startswith(
            ("rtsp://", "rtsps://")
        ):
            raise ValueError(
                "Camera URL must start with rtsp:// or rtsps://."
            )

    if current["source_type"] == "video":
        if not current["video_name"]:
            raise ValueError("Please select a video.")

        if Path(current["video_name"]).name != current["video_name"]:
            raise ValueError("Invalid video filename.")

        if Path(current["video_name"]).suffix.lower() not in ALLOWED_VIDEO_EXTENSIONS:
            raise ValueError("Unsupported video format.")

        video_path = VIDEOS_DIR / current["video_name"]

        if not video_path.is_file():
            raise FileNotFoundError("Selected video does not exist.")

    _write_settings_file(current)
    return current


def get_available_videos():
    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)

    videos = []

    for file in VIDEOS_DIR.iterdir():
        if (
            file.is_file()
            and file.suffix.lower() in ALLOWED_VIDEO_EXTENSIONS
        ):
            videos.append(file.name)

    return sorted(videos, key=str.lower)


def get_selected_video_path():
    settings = load_settings()

    if settings["source_type"] != "video":
        return None

    video_name = settings["video_name"]

    if not video_name:
        return None

    return VIDEOS_DIR / video_name
