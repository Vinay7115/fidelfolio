"""
Sheet Manager
-------------
Reads and sanitizes the investor messages dataset.
"""

import pandas as pd
import os

# Resolve path relative to project root (one level up from src/)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET_PATH = os.path.join(BASE_DIR, "dataset", "dataset.csv")


def read_dataset() -> tuple[list[dict], pd.DataFrame]:
    """
    Reads the CSV dataset, sanitizes it, and returns rows + dataframe.
    - Fills all NaN with empty string
    - Strips whitespace from string columns
    - Ensures Status and Compliance_flag columns exist
    """
    # Force Mobile to string so pandas never reads it as float (9876543210.0)
    df = pd.read_csv(DATASET_PATH, dtype={"Mobile": str})

    # Fill all NaN values with empty string
    df = df.fillna("")

    # Strip whitespace from all string columns
    str_cols = df.select_dtypes(include="object").columns
    df[str_cols] = df[str_cols].apply(lambda col: col.str.strip())

    # Remove any leftover .0 suffix on Mobile (e.g. "9876543210.0" → "9876543210")
    if "Mobile" in df.columns:
        df["Mobile"] = df["Mobile"].str.replace(r"\.0$", "", regex=True).str.strip()

    # Ensure output columns exist
    if "Status" not in df.columns:
        df["Status"] = ""
    if "Compliance_flag" not in df.columns:
        df["Compliance_flag"] = ""

    # Per spec: only process rows where status is empty or "Pending"
    # Mark new (empty status) rows as Pending; leave all others untouched
    df.loc[df["Status"].str.strip() == "", "Status"] = "Pending"

    # Filter to only unprocessed rows
    mask = df["Status"].isin(["Pending", ""])
    pending_df = df[mask].copy()

    # Store actual df index in each row so main.py can update the right row
    pending_df["_df_index"] = pending_df.index

    rows = pending_df.to_dict(orient="records")
    print(f"  {len(rows)} unprocessed row(s) of {len(df)} total (status = Pending/empty)")
    return rows, df




def save_dataset(df: pd.DataFrame) -> None:
    """
    Saves the updated dataframe (with Status and Compliance_flag) back to CSV.
    """
    df.to_csv(DATASET_PATH, index=False)
    print(f"\n💾 Results saved to: {DATASET_PATH}")