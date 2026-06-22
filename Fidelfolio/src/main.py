"""
Main Entry Point
----------------
Orchestrates the full pipeline:
  Dataset -> Validation -> Compliance Guardrail -> Decision -> Send / Block

Updates Status and Compliance_flag in the dataframe.
After processing all rows, waits for any future-scheduled timers to fire.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sheet_manager import read_dataset, save_dataset
from workflow import build_graph
from logger import log_event

SEPARATOR = "-" * 55


def main():
    print("\n" + "=" * 55)
    print("  AI-Driven Investment Communication Workflow")
    print("=" * 55 + "\n")

    rows, df = read_dataset()
    total = len(rows)
    print(f"Dataset loaded: {total} pending rows\n")
    log_event(f"Processing started: {total} pending rows")

    graph = build_graph()

    counts  = {}
    timers  = []   # collect future-schedule timers to join before exiting

    for i, row in enumerate(rows, start=1):
        name   = row.get("Name", f"Row {i}")
        df_idx = row.get("_df_index", i - 1)  # actual index in full df
        print(SEPARATOR)
        print(f"[{i}/{total}] Processing: {name}")

        try:
            state = graph.invoke({"row": row})

            status          = state.get("status", "Invalid")
            compliance_flag = state.get("compliance_flag", "")
            timer           = state.get("timer")

            df.at[df_idx, "Status"]          = status
            df.at[df_idx, "Compliance_flag"] = compliance_flag

            counts[status] = counts.get(status, 0) + 1

            # Collect pending timers so main.py waits for them
            if timer is not None:
                timers.append((timer, df_idx, mobile_of(row)))

        except Exception as e:
            print(f"  ERROR on row {i}: {e}")
            log_event(f"ERROR on row {i} ({name}): {e}")
            df.at[df_idx, "Status"]          = "Invalid"
            df.at[df_idx, "Compliance_flag"] = ""
            counts["Invalid"] = counts.get("Invalid", 0) + 1

    # Save initial statuses (Scheduled / Blocked / Invalid etc.)
    save_dataset(df)
    log_event("Initial processing complete. Waiting for scheduled timers...")

    # --- Wait for all future-scheduled SMS timers to fire ---
    if timers:
        print(f"\n{len(timers)} message(s) scheduled for future delivery.")
        print("Waiting for scheduled send times... (Ctrl+C to abort)\n")
        for timer, row_idx, mobile in timers:
            timer.join()
            # After timer fires, reload CSV and check if status updated to Sent/Failed
            import pandas as pd
            from sheet_manager import DATASET_PATH
            updated_df = pd.read_csv(DATASET_PATH)
            final_status = updated_df.at[row_idx, "Status"]
            print(f"  Row {row_idx + 1} delivery result: {final_status}")

    log_event("All processing complete.")

    print(f"\n" + "=" * 55)
    print("  SUMMARY  (Status values per spec)")
    print("=" * 55)
    print(f"  Total      : {total}")
    print(f"  Pending    : {counts.get('Pending', 0)}")
    print(f"  Scheduled  : {counts.get('Scheduled', 0)}")
    print(f"  Sent       : {counts.get('Sent', 0)}")
    print(f"  Blocked    : {counts.get('Blocked', 0)}")
    print(f"  Invalid    : {counts.get('Invalid', 0)}")
    print(f"  Failed     : {counts.get('Failed', 0)}")
    print("=" * 55 + "\n")
    log_event(
        f"Summary — Scheduled:{counts.get('Scheduled',0)} "
        f"Sent:{counts.get('Sent',0)} Blocked:{counts.get('Blocked',0)} "
        f"Invalid:{counts.get('Invalid',0)} Failed:{counts.get('Failed',0)}"
    )


def mobile_of(row: dict) -> str:
    return str(row.get("Mobile", "")).strip()


if __name__ == "__main__":
    main()