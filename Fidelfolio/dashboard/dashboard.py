"""
Streamlit Dashboard
-------------------
Displays processed results from the investor message workflow.
Run with: streamlit run dashboard/dashboard.py
"""

import streamlit as st
import pandas as pd
import subprocess
import time
import re
import sys
import os

# Add src/ to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sheet_manager import DATASET_PATH

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN_PY  = os.path.join(BASE_DIR, "src", "main.py")
LOG_PATH = os.path.join(BASE_DIR, "logs", "workflow.log")

# --- Page Config ---
st.set_page_config(
    page_title="Investment Compliance Dashboard",
    page_icon="📊",
    layout="wide"
)

st.title("📊 AI-Driven Investment Communication Dashboard")
st.caption("Upload your dataset, run the compliance workflow, and view results — all from here.")
st.markdown("---")


# ═══════════════════════════════════════════════════
# SECTION 1 — UPLOAD DATA SOURCE
# ═══════════════════════════════════════════════════
st.subheader("📂 Step 1 — Load Dataset")

tab_csv, tab_gsheet = st.tabs(["📁 Upload CSV File", "🔗 Google Sheet URL"])

data_loaded = False

# ---------- TAB 1: CSV Upload ----------
with tab_csv:
    st.markdown("Upload a `.csv` file exported from Google Sheets or any spreadsheet tool.")
    uploaded_file = st.file_uploader("Choose a CSV file", type=["csv"], label_visibility="collapsed")

    if uploaded_file is not None:
        try:
            uploaded_file.seek(0)
            preview_df = pd.read_csv(uploaded_file, dtype={"Mobile": str}).fillna("")
            # Strip .0 suffix from Mobile (pandas may add it for numeric-looking values)
            if "Mobile" in preview_df.columns:
                preview_df["Mobile"] = preview_df["Mobile"].str.replace(r"\.0$", "", regex=True).str.strip()
            st.session_state["uploaded_df"]   = preview_df
            st.session_state["uploaded_name"] = uploaded_file.name
            st.success(f"✅ File loaded — **{len(preview_df)} rows**, **{len(preview_df.columns)} columns**")
            st.dataframe(preview_df.head(5), use_container_width=True)
        except Exception as e:
            st.error(f"❌ Could not read file: {e}")


    # Button uses session_state — works even after rerun
    if "uploaded_df" in st.session_state:
        if st.button("💾 Use This File as Dataset", key="use_csv"):
            try:
                os.makedirs(os.path.dirname(DATASET_PATH), exist_ok=True)
                st.session_state["uploaded_df"].to_csv(DATASET_PATH, index=False)
                st.success(f"✅ Saved **{st.session_state['uploaded_name']}** → `dataset/` folder. Ready to run the workflow.")
                st.cache_data.clear()
                data_loaded = True
            except Exception as e:
                st.error(f"❌ Could not save file: {e}")



# ---------- TAB 2: Google Sheets URL ----------
with tab_gsheet:
    st.markdown("""
    Paste your **Google Sheet shareable link**.

    > **How to get the link:**
    > 1. Open your Google Sheet
    > 2. Click **Share → Anyone with the link → Viewer**
    > 3. Copy and paste the link below
    """)

    gsheet_url = st.text_input("Google Sheet URL", placeholder="https://docs.google.com/spreadsheets/d/...")

    if st.button("📥 Import from Google Sheet", key="import_gsheet"):
        if not gsheet_url.strip():
            st.warning("Please paste a Google Sheet URL first.")
        else:
            try:
                # Extract Sheet ID and optional GID from the URL
                match_id  = re.search(r"/spreadsheets/d/([a-zA-Z0-9_-]+)", gsheet_url)
                match_gid = re.search(r"gid=(\d+)", gsheet_url)

                if not match_id:
                    st.error("❌ Could not find a valid Google Sheet ID in the URL.")
                    st.stop()

                sheet_id = match_id.group(1)
                gid      = match_gid.group(1) if match_gid else "0"

                # Build the CSV export URL (works for publicly shared sheets)
                export_url = (
                    f"https://docs.google.com/spreadsheets/d/{sheet_id}"
                    f"/export?format=csv&gid={gid}"
                )

                with st.spinner("⏳ Fetching data from Google Sheets..."):
                    gsheet_df = pd.read_csv(export_url).fillna("")

                st.success(f"✅ Sheet imported — **{len(gsheet_df)} rows**, **{len(gsheet_df.columns)} columns**")
                st.dataframe(gsheet_df.head(5), use_container_width=True)

                os.makedirs(os.path.dirname(DATASET_PATH), exist_ok=True)
                gsheet_df.to_csv(DATASET_PATH, index=False)
                st.success("✅ Dataset saved! Ready to run the workflow.")
                st.cache_data.clear()
                data_loaded = True

            except Exception as e:
                st.error(f"❌ Failed to import sheet: {e}")
                st.info("Make sure the sheet is shared as **'Anyone with the link → Viewer'**.")

st.markdown("---")


# ═══════════════════════════════════════════════════
# SECTION 2 — RUN WORKFLOW
# ═══════════════════════════════════════════════════
st.subheader("▶ Step 2 — Run Workflow")

if st.button("🚀 Run Compliance Workflow", type="primary"):
    if not os.path.exists(DATASET_PATH):
        st.error("❌ No dataset found. Please upload a file or import a Google Sheet first.")
    else:
        utf8_env = os.environ.copy()
        utf8_env["PYTHONIOENCODING"] = "utf-8"
        utf8_env["PYTHONUTF8"] = "1"

        # Launch main.py as BACKGROUND process — dashboard does NOT wait
        proc = subprocess.Popen(
            [sys.executable, MAIN_PY],
            env=utf8_env,
            cwd=BASE_DIR
        )
        st.session_state["workflow_pid"] = proc.pid
        st.session_state["workflow_proc"] = proc
        st.success("🚀 Workflow started! Results will appear below as each row is processed.")
        st.cache_data.clear()
        st.rerun()   # immediately show current CSV state

# Show running banner if workflow process is still alive
if "workflow_proc" in st.session_state:
    proc = st.session_state["workflow_proc"]
    if proc.poll() is None:   # still running
        st.info("⚙️ Workflow is running in the background... dashboard auto-refreshes every 10s.")
    else:
        if proc.returncode == 0:
            st.success("✅ Workflow finished. All rows processed.")
        else:
            st.warning("⚠️ Workflow exited. Check the terminal for error details.")
        del st.session_state["workflow_proc"]


st.markdown("---")


# ═══════════════════════════════════════════════════
# SECTION 3 — RESULTS
# ═══════════════════════════════════════════════════
@st.cache_data(ttl=10)
def load_data():
    if not os.path.exists(DATASET_PATH):
        return pd.DataFrame()
    df = pd.read_csv(DATASET_PATH, dtype={"Mobile": str}).fillna("")
    if "Mobile" in df.columns:
        df["Mobile"] = df["Mobile"].str.replace(r"\.0$", "", regex=True).str.strip()
    return df

df = load_data()

if df.empty:
    st.info("📭 No results yet. Upload a dataset and run the workflow above.")
    st.stop()

total = len(df)

# Metrics
st.subheader("📊 Step 3 — Results")
col1, col2, col3, col4 = st.columns(4)
col1.metric("📋 Total", total)

if "Status" in df.columns and df["Status"].any():
    col2.metric("✅ Sent",    len(df[df["Status"] == "Sent"]))
    col3.metric("🚫 Blocked", len(df[df["Status"] == "Blocked"]))
    col4.metric("❌ Invalid", len(df[df["Status"].isin(["Invalid", "Error"])]))
else:
    col2.metric("✅ Sent", "—"); col3.metric("🚫 Blocked", "—"); col4.metric("❌ Invalid", "—")

st.markdown("---")

# Filters
st.subheader("🔍 Filter Records")
f1, f2, f3 = st.columns(3)
with f1:
    cats = ["All"] + sorted(df["Category"].dropna().unique().tolist()) if "Category" in df.columns else ["All"]
    sel_cat = st.selectbox("Category", cats)
with f2:
    stats = ["All"] + sorted(df["Status"].dropna().unique().tolist()) if "Status" in df.columns else ["All"]
    sel_status = st.selectbox("Status", stats)
with f3:
    search = st.text_input("Search Name", "")

filtered = df.copy()
if sel_cat    != "All": filtered = filtered[filtered["Category"] == sel_cat]
if sel_status != "All": filtered = filtered[filtered["Status"]   == sel_status]
if search:              filtered = filtered[filtered["Name"].str.contains(search, case=False, na=False)]

st.caption(f"Showing **{len(filtered)}** of **{total}** records")
# Convert all columns to str to avoid PyArrow type inference errors (e.g. mixed Mobile values)
st.dataframe(filtered.astype(str), width="stretch", height=400)


# Download updated CSV
csv_data = df.to_csv(index=False).encode("utf-8")
st.download_button("⬇️ Download Results as CSV", csv_data, "results.csv", "text/csv")

# Charts
ch1, ch2 = st.columns(2)
with ch1:
    if "Category" in df.columns and df["Category"].any():
        st.subheader("📈 By Category")
        st.bar_chart(df["Category"].value_counts())
with ch2:
    if "Compliance_flag" in df.columns and df["Compliance_flag"].any():
        st.subheader("🔍 Compliance Results")
        st.bar_chart(df["Compliance_flag"].value_counts())

# Log Viewer
st.markdown("---")
st.subheader("📝 Workflow Logs (last 50 lines)")
if os.path.exists(LOG_PATH):
    with open(LOG_PATH, "r") as f:
        lines = f.readlines()
    st.code("".join(lines[-50:]) if lines else "Log file is empty.", language="text")
else:
    st.info("No log file yet — run the workflow first.")

# --- Auto-refresh logic ---
st.markdown("---")
scheduled_count  = len(df[df["Status"] == "Scheduled"]) if "Status" in df.columns else 0
workflow_running = ("workflow_proc" in st.session_state and
                    st.session_state["workflow_proc"].poll() is None)

if workflow_running or scheduled_count > 0:
    if workflow_running and scheduled_count == 0:
        msg = "⚙️ Workflow processing rows... auto-refreshing every 5 seconds."
        interval = 5
    else:
        msg = (f"⏳ **{scheduled_count} message(s) scheduled for future delivery.** "
               "Auto-refreshing every 10 seconds until delivered.")
        interval = 10

    st.warning(msg)
    countdown = st.empty()
    for sec in range(interval, 0, -1):
        countdown.caption(f"Next refresh in {sec}s...")
        time.sleep(1)
    st.cache_data.clear()
    st.rerun()
else:
    if "Status" in df.columns and df["Status"].isin(["Sent","Failed","Blocked","Invalid"]).any():
        st.success("✅ All done. No pending deliveries.")
    if st.button("🔄 Refresh Data"):
        st.cache_data.clear()
        st.rerun()

