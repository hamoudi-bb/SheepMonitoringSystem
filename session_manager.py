from database import initialize_db, save_count, get_all_records
from datetime import date


def get_today_results():

    records = get_all_records()
    today = date.today().strftime("%Y-%m-%d")

    morning = None
    evening = None

    for record in records:

        if record["recorded_at"].startswith(today):

            if record["session_type"] == "morning_exit":
                if morning is None:
                    morning = record

            elif record["session_type"] == "evening_return":
                if evening is None:
                    evening = record

    return morning, evening


def compare_results():

    morning, evening = get_today_results()

    if morning is None or evening is None:
        return {
            "status": "waiting",
            "message": "Waiting for both sessions"
        }

    difference = morning["count"] - evening["count"]

    if difference > 0:
        return {
            "status": "warning",
            "difference": difference,
            "message": f"{difference} sheep are not accounted for"
        }

    elif difference < 0:
        return {
            "status": "excess",
            "difference": abs(difference),
            "message": "Evening count is greater than morning count"
        }

    return {
        "status": "complete",
        "difference": 0,
        "message": "All sheep are accounted for"
    }
