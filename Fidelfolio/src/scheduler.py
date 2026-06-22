"""
Scheduler
---------
- Schedules approved messages using threading.Timer
- Prevents duplicates using Mobile number as a unique key
- Updates status to "Sent" or "Failed" in the CSV after delivery
"""

from datetime import datetime
import threading
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from logger import log_event

# --- Duplicate prevention: track scheduled mobiles within this run ---
_scheduled_mobiles: set = set()
_lock = threading.Lock()


def schedule_message(row: dict) -> str:
    """
    Schedule a message for delivery.

    Returns:
        "Scheduled"  — successfully queued for future delivery
        "Blocked"    — duplicate mobile, already scheduled in this run
        "Sent"       — past schedule, delivered immediately
        "Failed"     — error during scheduling
    """
    mobile = str(row.get("Mobile", "")).strip()
    name   = row.get("Name", "Unknown")

    # --- Duplicate check ---
    with _lock:
        if mobile in _scheduled_mobiles:
            print(f"  Duplicate skipped for {name} ({mobile}) -> Blocked")
            log_event(f"Duplicate blocked: {name} ({mobile})")
            return "Blocked"
        _scheduled_mobiles.add(mobile)

    # --- Parse schedule time ---
    schedule_str = str(row.get("Schedule", "")).strip()

    DATETIME_FORMATS = [
        "%m/%d/%Y %H:%M",
        "%m/%d/%Y %I:%M",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H:%M:%S",
    ]

    run_time = None
    for fmt in DATETIME_FORMATS:
        try:
            run_time = datetime.strptime(schedule_str, fmt)
            break
        except ValueError:
            continue

    if run_time is None:
        log_event(f"Invalid schedule format for {name} — delivered immediately.")
        return _deliver(row)

    delay = (run_time - datetime.now()).total_seconds()

    if delay <= 0:
        # Past or immediate — deliver now
        print(f"  📤 Schedule passed — delivering immediately for {name}")
        log_event(f"Schedule past for {name} — delivering immediately")
        return _deliver(row)
    else:
        # Future — queue with timer (NOT daemon so main.py waits for it)
        timer = threading.Timer(delay, _deliver, args=[row])
        timer.start()
        print(f"  📅 Scheduled for {run_time} ({delay:.0f}s from now) — process will wait")
        log_event(f"Scheduled: {name} at {run_time}")
        return "Scheduled", timer


def _deliver(row: dict) -> str:
    """
    Perform the actual message delivery.
    Updates the CSV with Sent or Failed status after delivery.

    Returns: "Sent" or "Failed"
    """
    name   = row.get("Name", "Unknown")
    mobile = row.get("Mobile", "")

    try:
        from sender import send_message
        send_message(row)
        log_event(f"Sent: {name} ({mobile})")
        _update_row_status(mobile, status="Sent")
        return "Sent"

    except Exception as e:
        print(f"  ✖ Delivery failed for {name}: {e}")
        log_event(f"Failed: {name} ({mobile}) — {e}")
        _update_row_status(mobile, status="Failed")
        return "Failed"


def _update_row_status(mobile: str, status: str) -> None:
    """Update the Status column in the CSV for this mobile number after delivery."""
    try:
        import pandas as pd
        from sheet_manager import DATASET_PATH

        df = pd.read_csv(DATASET_PATH)

        # Normalize mobile for comparison (strips .0 from float-read numbers)
        mobile_clean = str(mobile).strip().split(".")[0]
        df["_mobile_key"] = df["Mobile"].astype(str).str.strip().str.split(".").str[0]
        df.loc[df["_mobile_key"] == mobile_clean, "Status"] = status
        df.drop(columns=["_mobile_key"], inplace=True)

        df.to_csv(DATASET_PATH, index=False)
        print(f"  Status updated to '{status}' for {mobile_clean}")
    except Exception as e:
        print(f"  Warning: could not update status for {mobile}: {e}")
        log_event(f"Could not update status for {mobile}: {e}")