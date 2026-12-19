import json
import threading
import time
from datetime import datetime, date

from app_paths import SCHEDULE_FILE
from counting_engine import start_counting, get_counting_status
from settings_manager import load_settings
from session_manager import get_today_results


# ==========================================
# DEFAULT SETTINGS
# ==========================================

DEFAULT_SCHEDULE = {
    "enabled": False,
    "morning": {
        "enabled": False,
        "start": "07:00",
        "end": "09:00"
    },
    "evening": {
        "enabled": False,
        "start": "18:00",
        "end": "20:00"
    }
}


# ==========================================
# THREAD CONTROL
# ==========================================

scheduler_running = False
scheduler_thread = None
scheduler_lock = threading.Lock()

attempted_sessions = set()


# ==========================================
# TIME VALIDATION
# ==========================================

def validate_time(value):

    if not isinstance(value, str):
        raise ValueError("Time must be a string.")

    try:
        parsed = datetime.strptime(value, "%H:%M")
        if parsed.strftime("%H:%M") != value:
            raise ValueError()
    except ValueError:
        raise ValueError("Time must use HH:MM format.")

    return value


def time_to_minutes(value):

    validate_time(value)

    hours, minutes = map(int, value.split(":"))

    return hours * 60 + minutes


# ==========================================
# LOAD SCHEDULE
# ==========================================

def load_schedule():

    if not SCHEDULE_FILE.exists():
        save_schedule(DEFAULT_SCHEDULE)
        return DEFAULT_SCHEDULE.copy()

    try:
        with open(SCHEDULE_FILE, "r", encoding="utf-8") as file:
            saved = json.load(file)

        schedule = {
            "enabled": saved.get(
                "enabled",
                DEFAULT_SCHEDULE["enabled"]
            )
        }

        for session in ("morning", "evening"):

            schedule[session] = DEFAULT_SCHEDULE[session].copy()

            if isinstance(saved.get(session), dict):
                schedule[session].update(saved[session])

        return schedule

    except (OSError, json.JSONDecodeError, AttributeError):

        save_schedule(DEFAULT_SCHEDULE)

        return {
            "enabled": False,
            "morning": DEFAULT_SCHEDULE["morning"].copy(),
            "evening": DEFAULT_SCHEDULE["evening"].copy()
        }


# ==========================================
# SAVE SCHEDULE
# ==========================================

def save_schedule(schedule):

    if not isinstance(schedule, dict):
        raise ValueError("Invalid schedule data.")

    current = {
        "enabled": schedule.get("enabled", True),
        "morning": DEFAULT_SCHEDULE["morning"].copy(),
        "evening": DEFAULT_SCHEDULE["evening"].copy()
    }

    for session in ("morning", "evening"):

        if isinstance(schedule.get(session), dict):
            current[session].update(schedule[session])

    for session in ("morning", "evening"):

        current[session]["start"] = validate_time(
            current[session]["start"]
        )

        current[session]["end"] = validate_time(
            current[session]["end"]
        )

        if not isinstance(current[session]["enabled"], bool):
            raise ValueError("Session enabled must be true or false.")

        if time_to_minutes(current[session]["end"]) <= time_to_minutes(
            current[session]["start"]
        ):
            raise ValueError(
                f"{session.capitalize()} end time must be after start time."
            )

    if not isinstance(current["enabled"], bool):
        raise ValueError("Schedule enabled must be true or false.")

    morning_start = time_to_minutes(current["morning"]["start"])
    morning_end = time_to_minutes(current["morning"]["end"])

    evening_start = time_to_minutes(current["evening"]["start"])
    evening_end = time_to_minutes(current["evening"]["end"])

    if (
        current["morning"]["enabled"]
        and current["evening"]["enabled"]
        and morning_start < evening_end
        and evening_start < morning_end
    ):
        raise ValueError("Morning and evening sessions cannot overlap.")

    SCHEDULE_FILE.parent.mkdir(parents=True, exist_ok=True)

    temporary_file = SCHEDULE_FILE.with_suffix(".tmp")

    with open(temporary_file, "w", encoding="utf-8") as file:
        json.dump(current, file, indent=4, ensure_ascii=False)

    temporary_file.replace(SCHEDULE_FILE)

    return current


# ==========================================
# COUNTING STATUS
# ==========================================

def is_counting_active():

    try:
        status = get_counting_status()

        if isinstance(status, dict):
            return bool(
                status.get("is_running", status.get("running", False))
            )

        return bool(status)

    except Exception as error:
        print("Could not read counting status:", error)
        return True


# ==========================================
# CHECK COMPLETED SESSIONS
# ==========================================

def session_already_completed(session_type):

    morning, evening = get_today_results()

    if session_type == "morning_exit":
        return morning is not None

    if session_type == "evening_return":
        return evening is not None

    return False


# ==========================================
# CHECK AND START SCHEDULED SESSION
# ==========================================

def check_schedule():

    global attempted_sessions

    now = datetime.now()
    today = date.today()

    # Remove attempts from previous days.
    attempted_sessions = {
        item for item in attempted_sessions
        if item[0] == today
    }

    schedule = load_schedule()

    if not schedule["enabled"]:
        return

    # Automatic sessions require a live camera.
    settings = load_settings()

    if settings.get("source_type") != "live":
        return

    sessions = [
        ("morning", "morning_exit"),
        ("evening", "evening_return")
    ]

    for schedule_name, session_type in sessions:

        session = schedule[schedule_name]

        if not session["enabled"]:
            continue

        start_time = datetime.strptime(
            session["start"], "%H:%M"
        ).time()

        end_time = datetime.strptime(
            session["end"], "%H:%M"
        ).time()

        start_datetime = datetime.combine(today, start_time)
        end_datetime = datetime.combine(today, end_time)

        # Session is active only inside [start, end).
        if not (start_datetime <= now < end_datetime):
            continue

        attempt_key = (today, session_type)

        if attempt_key in attempted_sessions:
            continue

        if session_already_completed(session_type):
            attempted_sessions.add(attempt_key)
            continue

        if is_counting_active():
            continue

        remaining_seconds = int(
            (end_datetime - now).total_seconds()
        )

        if remaining_seconds <= 0:
            continue

        try:

            print(
                f"Starting scheduled session: {session_type}"
            )

            start_counting(
                session_type,
                duration_seconds=remaining_seconds
            )

            attempted_sessions.add(attempt_key)

        except Exception as error:

            print(
                f"Could not start {session_type}: {error}"
            )


# ==========================================
# SCHEDULER LOOP
# ==========================================

def scheduler_loop():

    global scheduler_running

    print("Sheep scheduler started.")

    while scheduler_running:

        try:
            check_schedule()

        except Exception as error:
            print("Scheduler error:", error)

        time.sleep(10)

    print("Sheep scheduler stopped.")


# ==========================================
# START SCHEDULER
# ==========================================

def start_scheduler():

    global scheduler_running
    global scheduler_thread

    with scheduler_lock:

        if scheduler_running:
            return

        scheduler_running = True

        scheduler_thread = threading.Thread(
            target=scheduler_loop,
            name="SheepScheduler",
            daemon=True
        )

        scheduler_thread.start()


# ==========================================
# STOP SCHEDULER
# ==========================================

def stop_scheduler():

    global scheduler_running

    scheduler_running = False


# ==========================================
# GET SCHEDULER STATUS
# ==========================================

def get_scheduler_status():

    return {
        "running": scheduler_running,
        "schedule": load_schedule()
    }


