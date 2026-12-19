from ultralytics import YOLO
import torch
import cv2
import threading
import time

from app_paths import MODEL_PATH, IMAGE_SIZE

from database import initialize_db, save_count
from settings_manager import (
    load_settings,
    get_selected_video_path
)


# ==========================================
# PROJECT SETTINGS
# ==========================================

LINE_Y = 500
MARGIN = 15

DEFAULT_DURATION_MINUTES = 120

DISPLAY_WIDTH = 960
DISPLAY_HEIGHT = 540

WINDOW_NAME = "Sheep Counting - Live Camera"

torch.set_num_threads(4)


# ==========================================
# SESSION STATE
# ==========================================

is_running = False
current_count = 0
current_session = None
last_result = None
error_message = None

display_enabled = False

lock = threading.Lock()


# ==========================================
# VIDEO DISPLAY CONTROL
# ==========================================

def set_video_display(enabled):

    global display_enabled

    with lock:
        display_enabled = bool(enabled)

        return {
            "success": True,
            "display_enabled": display_enabled
        }


def get_video_display():

    with lock:
        return display_enabled


# ==========================================
# COUNTING ENGINE
# ==========================================

def run_counting(
    session_type,
    duration_minutes=DEFAULT_DURATION_MINUTES,
    show_video=False,
    duration_seconds=None,
    _reserved=False
):

    global is_running
    global current_count
    global current_session
    global last_result
    global error_message
    global display_enabled

    with lock:

        if is_running and not _reserved:
            return

        if not _reserved:
            is_running = True

        current_count = 0
        current_session = session_type
        last_result = None
        error_message = None

        display_enabled = bool(show_video)

    cap = None
    window_created = False

    try:

        initialize_db()

        # ==================================
        # DETERMINE SESSION DURATION
        # ==================================

        if duration_seconds is not None:
            session_duration = float(duration_seconds)
        else:
            session_duration = float(duration_minutes) * 60

        if session_duration <= 0:
            raise ValueError("Session duration must be positive.")

        # ==================================
        # LOAD SOURCE SETTINGS
        # ==================================

        settings = load_settings()

        source_type = settings["source_type"]

        if source_type == "live":

            stream_url = settings["stream_url"]

            print("Source: Live Camera")
            print("Connecting to:", stream_url)

            cap = cv2.VideoCapture(
                stream_url,
                cv2.CAP_FFMPEG
            )

            source_name = "Live Camera"

        elif source_type == "video":

            video_path = get_selected_video_path()

            if video_path is None or not video_path.is_file():
                raise FileNotFoundError(
                    "Selected video does not exist."
                )

            print("Source: Saved Video")
            print("Opening:", video_path.name)

            cap = cv2.VideoCapture(str(video_path))

            source_name = video_path.name

        else:

            raise ValueError("Invalid video source type.")

        if not cap.isOpened():
            raise ConnectionError(
                "Could not open the selected video source."
            )

        print("Video source opened successfully!")

        # ==================================
        # LOAD YOLO MODEL
        # ==================================

        if not MODEL_PATH.exists():
            raise FileNotFoundError(
                f"Model not found: {MODEL_PATH}"
            )

        print("Loading YOLO model...")

        model = YOLO(str(MODEL_PATH))

        # ==================================
        # COUNTING VARIABLES
        # ==================================

        count_in = 0

        previous_y = {}
        counted_ids = set()

        start_time = time.monotonic()
        deadline = start_time + session_duration

        frame_count = 0

        # ==================================
        # PROCESS VIDEO
        # ==================================

        while True:

            if source_type == "live":

                remaining = deadline - time.monotonic()

                if remaining <= 0:
                    print("Scheduled counting time ended.")
                    break

            success, frame = cap.read()

            if not success:

                if source_type == "video":
                    print("Video finished.")
                    break

                raise ConnectionError(
                    "Camera stream stopped or frame reception failed."
                )

            frame_count += 1

            # ==================================
            # YOLO + BYTETRACK
            # ==================================

            results = model.track(
                source=frame,
                imgsz=IMAGE_SIZE,
                conf=0.25,
                device="CPU",
                tracker="bytetrack.yaml",
                persist=True,
                verbose=False
            )

            result = results[0]

            # ==================================
            # SHEEP COUNTING
            # ==================================

            if (
                result.boxes is not None
                and result.boxes.id is not None
            ):

                boxes = result.boxes.xyxy.cpu().numpy()
                ids = result.boxes.id.int().cpu().tolist()

                for box, track_id in zip(boxes, ids):

                    x1, y1, x2, y2 = box
                    center_y = (y1 + y2) / 2.0

                    old_y = previous_y.get(track_id)

                    if (
                        old_y is not None
                        and track_id not in counted_ids
                    ):

                        if session_type == "morning_exit":
                            crossed = (
                                old_y < LINE_Y
                                and center_y >= LINE_Y
                            )
                        else:
                            crossed = (
                                old_y > LINE_Y
                                and center_y <= LINE_Y
                            )

                        if crossed:
                            count_in += 1
                            counted_ids.add(track_id)

                    previous_y[track_id] = center_y

            with lock:
                current_count = count_in
                should_display = display_enabled

            # ==================================
            # DYNAMIC DISPLAY CONTROL
            # ==================================

            if should_display:

                if not window_created:

                    cv2.namedWindow(
                        WINDOW_NAME,
                        cv2.WINDOW_NORMAL
                    )

                    cv2.resizeWindow(
                        WINDOW_NAME,
                        DISPLAY_WIDTH,
                        DISPLAY_HEIGHT
                    )

                    window_created = True

                display_frame = result.plot()

                original_height, original_width = display_frame.shape[:2]

                display_frame = cv2.resize(
                    display_frame,
                    (DISPLAY_WIDTH, DISPLAY_HEIGHT),
                    interpolation=cv2.INTER_AREA
                )

                display_height, display_width = display_frame.shape[:2]

                display_line_y = int(
                    LINE_Y * display_height / original_height
                )

                cv2.line(
                    display_frame,
                    (0, display_line_y),
                    (display_width, display_line_y),
                    (0, 255, 255),
                    2
                )

                cv2.putText(
                    display_frame,
                    f"COUNT: {count_in}",
                    (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.9,
                    (0, 255, 0),
                    2
                )

                cv2.putText(
                    display_frame,
                    f"SESSION: {session_type}",
                    (20, 75),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2
                )

                cv2.putText(
                    display_frame,
                    f"SOURCE: {source_type}",
                    (20, 105),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (255, 255, 255),
                    2
                )

                cv2.putText(
                    display_frame,
                    "Press Q to stop",
                    (20, 135),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (0, 255, 255),
                    2
                )

                cv2.imshow(
                    WINDOW_NAME,
                    display_frame
                )

                key = cv2.waitKey(1) & 0xFF

                if key == ord("q"):

                    print("Counting stopped by user.")
                    break

            else:

                if window_created:

                    cv2.destroyWindow(WINDOW_NAME)
                    window_created = False

        # ==================================
        # SAVE RESULT
        # ==================================

        if frame_count == 0:
            raise RuntimeError(
                "No video frames were processed."
            )

        save_count(
            session_type,
            count_in,
            source_name
        )

        with lock:
            last_result = count_in

        print("--------------------------------")
        print("Counting completed successfully!")
        print("Source:", source_name)
        print("Total count:", count_in)
        print("--------------------------------")

    except Exception as error:

        with lock:
            error_message = str(error)

        print("Counting error:", error)

    finally:

        if cap is not None:
            cap.release()

        if window_created:
            cv2.destroyWindow(WINDOW_NAME)

        with lock:
            is_running = False
            display_enabled = False


# ==========================================
# START COUNTING
# ==========================================

def start_counting(
    session_type,
    duration_minutes=DEFAULT_DURATION_MINUTES,
    show_video=False,
    duration_seconds=None
):

    global is_running

    if session_type not in [
        "morning_exit",
        "evening_return"
    ]:
        return False

    if duration_seconds is not None:

        if duration_seconds <= 0:
            return False

    elif duration_minutes <= 0:

        return False

    with lock:

        if is_running:
            return False

        is_running = True

    thread = threading.Thread(
        target=run_counting,
        kwargs={
            "session_type": session_type,
            "duration_minutes": duration_minutes,
            "show_video": show_video,
            "duration_seconds": duration_seconds,
            "_reserved": True
        },
        daemon=True
    )

    try:

        thread.start()

    except Exception:

        with lock:
            is_running = False

        raise

    return True


# ==========================================
# COUNTING STATUS
# ==========================================

def get_counting_status():

    with lock:

        return {
            "is_running": is_running,
            "current_count": current_count,
            "current_session": current_session,
            "last_result": last_result,
            "error": error_message,
            "display_enabled": display_enabled
        }


# ==========================================
# TEST MODE
# ==========================================

if __name__ == "__main__":

    print("Starting counting test...")

    run_counting(
        "morning_exit",
        duration_minutes=1,
        show_video=True
    )

    print("\nFinal status:")
    print(get_counting_status())