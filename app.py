import streamlit as st
import sqlite3
import pandas as pd
import os
from PIL import Image
from google import genai
from google.genai import types
from datetime import datetime
from io import BytesIO
from pathlib import Path

# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="CivicLight AI",
    page_icon="💡",
    layout="wide"
)

# ==================================================
# DATABASE CONFIGURATION
# ==================================================

DB_NAME = Path(__file__).parent / "civiclight.db"


def create_database():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            location TEXT,
            damage TEXT,
            severity TEXT,
            recommendation TEXT,
            status TEXT DEFAULT 'Pending',
            created_at TEXT
        )
    """)

    cursor.execute("PRAGMA table_info(reports)")
    existing_columns = [column[1] for column in cursor.fetchall()]

    required_columns = {
        "location": "TEXT",
        "damage": "TEXT",
        "severity": "TEXT",
        "recommendation": "TEXT",
        "status": "TEXT DEFAULT 'Pending'",
        "created_at": "TEXT"
    }

    for column_name, column_type in required_columns.items():
        if column_name not in existing_columns:
            cursor.execute(
                f"ALTER TABLE reports ADD COLUMN "
                f"{column_name} {column_type}"
            )

    conn.commit()
    conn.close()


def save_report(location, damage, severity, recommendation):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO reports
        (location, damage, severity, recommendation, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        location,
        damage,
        severity,
        recommendation,
        "Pending",
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    conn.commit()
    conn.close()


def get_reports():
    conn = sqlite3.connect(DB_NAME)

    df = pd.read_sql_query(
        "SELECT * FROM reports ORDER BY id DESC",
        conn
    )

    conn.close()
    return df


create_database()

# ==================================================
# GEMINI API CONFIGURATION
# ==================================================

# Paste your actual Google AI Studio API key between the quotes.
# Do not share this key or upload it publicly.
# ==================================================
# GEMINI API CONFIGURATION
# ==================================================

API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

client = None

if API_KEY:
    try:
        client = genai.Client(api_key=API_KEY)
    except Exception as error:
        st.sidebar.error(f"Gemini setup error: {error}")

# ==================================================
# SIDEBAR
# ==================================================

st.sidebar.title("💡 CivicLight AI")
st.sidebar.caption("Smart Streetlight Monitoring System")
st.sidebar.divider()

if client is not None:
    st.sidebar.success("Gemini client configured")
else:
    st.sidebar.warning("Gemini API key is not configured")

page = st.sidebar.radio(
    "Navigation",
    [
        "Dashboard",
        "AI Damage Detection",
        "Report Damage",
        "Maintenance Tracking",
        "Reports"
    ]
)

# ==================================================
# DASHBOARD
# ==================================================

if page == "Dashboard":

    st.title("💡 CivicLight AI Dashboard")
    st.write("AI-powered streetlight damage monitoring system.")

    df = get_reports()

    total = len(df)
    pending = len(df[df["status"] == "Pending"]) if total else 0
    in_progress = len(df[df["status"] == "In Progress"]) if total else 0
    completed = len(df[df["status"] == "Completed"]) if total else 0

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Reports", total)
    col2.metric("Pending Repairs", pending)
    col3.metric("In Progress", in_progress)
    col4.metric("Completed Repairs", completed)

    st.divider()
    st.subheader("Recent Streetlight Reports")

    if not df.empty:
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No streetlight reports available yet.")

# ==================================================
# AI DAMAGE DETECTION
# ==================================================

elif page == "AI Damage Detection":

    st.title("🔍 AI Streetlight Damage Detection")

    st.write(
        "Upload a streetlight image. Gemini AI will analyse "
        "visible damage and suggest maintenance actions."
    )

    uploaded_file = st.file_uploader(
        "Upload Streetlight Image",
        type=["jpg", "jpeg", "png"]
    )

    location = st.text_input(
        "Streetlight Location",
        placeholder="Example: Main Road, Block A"
    )

    if uploaded_file is not None:

        try:
            image = Image.open(uploaded_file).convert("RGB")

            st.image(
                image,
                caption="Uploaded Streetlight Image",
                use_container_width=True
            )

            if st.button("Analyse Image", type="primary"):

                if client is None:
                    st.error(
                        "Gemini is not configured. Add a valid API key "
                        "in the API_KEY variable near the top of app.py."
                    )

                else:
                    with st.spinner("Gemini AI is analysing the image..."):

                        try:
                            image_bytes = BytesIO()
                            image.save(image_bytes, format="JPEG")

                            prompt = """
You are an AI assistant for a streetlight maintenance monitoring system.

Analyse the uploaded image and provide:

1. Streetlight Detected: Yes, No, or Unclear
2. Damage Detected: Yes, No, or Unclear
3. Damage Type: Describe only visible damage.
4. Severity: Low, Medium, High, or Unknown
5. Recommended Maintenance: Suggest a suitable action.

Look for visible issues such as:
- Broken streetlight
- Damaged pole
- Exposed wires
- Broken lamp
- Tilted pole
- Other visible damage

If the image does not show a streetlight or is unclear,
say so clearly. Do not invent damage. Do not claim to
confirm electrical faults from an image alone.

Use clear headings in your response.
"""

                            response = client.models.generate_content(
                                model="gemini-3.5-flash",
                                contents=[
                                    prompt,
                                    types.Part.from_bytes(
                                        data=image_bytes.getvalue(),
                                        mime_type="image/jpeg"
                                    )
                                ]
                            )

                            result = response.text

                            if not result:
                                raise ValueError(
                                    "Gemini returned an empty response."
                                )

                            st.session_state["ai_result"] = result
                            st.session_state["ai_location"] = (
                                location.strip() or "Not specified"
                            )

                        except Exception as error:
                            st.error(
                                f"Image analysis failed: {error}"
                            )

            # Show the result after Streamlit reruns
            if st.session_state.get("ai_result"):

                st.divider()
                st.subheader("AI Detection Result")

                st.markdown(st.session_state["ai_result"])

                if st.button("Save AI Report"):

                    save_report(
                        st.session_state.get(
                            "ai_location", "Not specified"
                        ),
                        "AI Image Analysis",
                        "Review AI result",
                        st.session_state["ai_result"]
                    )

                    st.session_state.pop("ai_result", None)
                    st.session_state.pop("ai_location", None)

                    st.success("AI report saved successfully!")

        except Exception as error:
            st.error(f"Unable to open image: {error}")

# ==================================================
# REPORT DAMAGE
# ==================================================

elif page == "Report Damage":

    st.title("📝 Report Streetlight Damage")
    st.write("Submit a streetlight maintenance complaint.")

    with st.form("report_form"):

        location = st.text_input(
            "Streetlight Location",
            placeholder="Enter location"
        )

        damage = st.selectbox(
            "Damage Type",
            [
                "Broken Light",
                "Damaged Pole",
                "Exposed Wires",
                "Light Not Working",
                "Tilted Pole",
                "Other"
            ]
        )

        severity = st.selectbox(
            "Severity",
            ["Low", "Medium", "High"]
        )

        recommendation = st.text_area(
            "Additional Details",
            placeholder="Describe the problem..."
        )

        submitted = st.form_submit_button("Submit Report")

        if submitted:

            if location.strip() and recommendation.strip():

                save_report(
                    location.strip(),
                    damage,
                    severity,
                    recommendation.strip()
                )

                st.success(
                    "Streetlight report submitted successfully!"
                )

            else:
                st.warning(
                    "Please enter the location and additional details."
                )

# ==================================================
# MAINTENANCE TRACKING
# ==================================================

elif page == "Maintenance Tracking":

    st.title("🛠️ Maintenance Tracking")

    df = get_reports()

    if df.empty:
        st.info("No maintenance reports available.")

    else:
        st.subheader("All Maintenance Records")
        st.dataframe(df, use_container_width=True)

        report_ids = df["id"].tolist()

        selected_id = st.selectbox(
            "Select Report ID",
            report_ids
        )

        new_status = st.selectbox(
            "Update Maintenance Status",
            ["Pending", "In Progress", "Completed"]
        )

        if st.button("Update Status"):

            conn = sqlite3.connect(DB_NAME)
            cursor = conn.cursor()

            cursor.execute(
                "UPDATE reports SET status = ? WHERE id = ?",
                (new_status, selected_id)
            )

            conn.commit()
            conn.close()

            st.success("Maintenance status updated successfully!")
            st.rerun()

# ==================================================
# REPORTS
# ==================================================

elif page == "Reports":

    st.title("📊 Streetlight Reports")

    df = get_reports()

    if df.empty:
        st.info("No reports available to export.")

    else:
        st.subheader("All Streetlight Reports")
        st.dataframe(df, use_container_width=True)

        csv_data = df.to_csv(index=False).encode("utf-8")

        st.download_button(
            label="📥 Download Reports as CSV",
            data=csv_data,
            file_name="civiclight_reports.csv",
            mime="text/csv"
        )

        st.success(f"Total reports available: {len(df)}")

# ==================================================
# FOOTER
# ==================================================

st.sidebar.divider()
st.sidebar.caption("CivicLight AI | Smart City Maintenance")
