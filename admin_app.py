import sqlite3
import json
import time
import streamlit as st
import pandas as pd

DB_PATH = "candidates.db"

st.set_page_config(page_title="TalentScout Admin Dashboard", page_icon="📊", layout="wide")
st.title("📊 TalentScout Admin Dashboard")

# ----------------------------
# Database fetch
# ----------------------------
def fetch_conversations():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM conversations ORDER BY id DESC")
    rows = c.fetchall()
    cols = [desc[0] for desc in c.description]
    conn.close()
    return pd.DataFrame(rows, columns=cols)

df = fetch_conversations()

# ----------------------------
# Filters
# ----------------------------
st.sidebar.header("Filters")
role_filter = st.sidebar.text_input("Filter by Role")
email_filter = st.sidebar.text_input("Filter by Email")
keyword_filter = st.sidebar.text_input("Search in transcript (e.g., React, Django)")

filtered = df.copy()
if role_filter:
    filtered = filtered[filtered["role"].str.contains(role_filter, case=False, na=False)]
if email_filter:
    filtered = filtered[filtered["email"].str.contains(email_filter, case=False, na=False)]

# Keyword search inside transcripts
if keyword_filter:
    def contains_keyword(json_str):
        try:
            transcript = json.loads(json_str)
            for m in transcript:
                if keyword_filter.lower() in m["content"].lower():
                    return True
        except:
            return False
        return False
    filtered = filtered[filtered["transcript_json"].apply(contains_keyword)]

# ----------------------------
# Display Table
# ----------------------------
st.subheader("Candidate Records")
if filtered.empty:
    st.info("No records found for the filters applied.")
else:
    # Convert timestamp
    filtered["timestamp"] = filtered["timestamp"].apply(
        lambda t: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))
    )
    st.dataframe(filtered[[
        "id", "timestamp", "name", "email", "phone", "role", "location", "experience", "tech_stack"
    ]], use_container_width=True)

# ----------------------------
# View Transcript
# ----------------------------
st.subheader("📜 Conversation Transcript")
selected_id = st.number_input("Enter Candidate ID to view transcript", min_value=1, step=1)

if selected_id:
    match = df[df["id"] == selected_id]
    if not match.empty:
        transcript_json = match.iloc[0]["transcript_json"]
        try:
            transcript = json.loads(transcript_json)
            for m in transcript:
                if m["role"] == "assistant":
                    with st.chat_message("assistant"):
                        st.markdown(m["content"])
                else:
                    with st.chat_message("user"):
                        st.markdown(m["content"])
        except Exception as e:
            st.error(f"Could not parse transcript JSON: {e}")

# ----------------------------
# Export Options
# ----------------------------
st.subheader("⬇️ Export Data")
export_type = st.radio("Export format", ["CSV", "JSON"], horizontal=True)

if st.button("Download Export"):
    if export_type == "CSV":
        st.download_button(
            "Download CSV",
            df.to_csv(index=False).encode("utf-8"),
            "candidates.csv",
            "text/csv"
        )
    else:
        st.download_button(
            "Download JSON",
            df.to_json(orient="records", force_ascii=False, indent=2).encode("utf-8"),
            "candidates.json",
            "application/json"
        )
