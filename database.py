import sqlite3
from datetime import datetime

DB_FILE = "interview_log.db"

def initialize_db():
    """
    Creates the database tables if they don't exist.
    UPDATED to include the 'interview_mode' column.
    """
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # --- 1. Create interviews table with new column ---
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS interviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_description TEXT NOT NULL,
        interview_mode TEXT NOT NULL, 
        start_time TEXT NOT NULL
    );
    """)

    # --- 2. Create records table (unchanged) ---
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        interview_id INTEGER NOT NULL,
        question TEXT NOT NULL,
        answer TEXT NOT NULL,
        feedback TEXT NOT NULL,
        score INTEGER NOT NULL,
        timestamp TEXT NOT NULL,
        FOREIGN KEY (interview_id) REFERENCES interviews (id)
    );
    """)

    conn.commit()
    conn.close()

def create_interview_session(job_description, interview_mode):
    """
    Logs a new interview session and returns its ID.
    UPDATED to accept and save the 'interview_mode'.
    """
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    start_time = datetime.now().isoformat()

    # --- 3. Insert into table with new column ---
    cursor.execute(
        "INSERT INTO interviews (job_description, interview_mode, start_time) VALUES (?, ?, ?)",
        (job_description, interview_mode, start_time)
    )

    conn.commit()
    session_id = cursor.lastrowid
    conn.close()
    return session_id

def save_record(interview_id, question, answer, feedback, score):
    """
    Saves a single Q&A record to the database (unchanged).
    """
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    timestamp = datetime.now().isoformat()

    cursor.execute(
        """
        INSERT INTO records (interview_id, question, answer, feedback, score, timestamp)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (interview_id, question, answer, feedback, score, timestamp)
    )

    conn.commit()
    conn.close()

# NOTE: You will also need a function to retrieve data for the dashboard (load_data).
# Since you used a separate file for the dashboard (pages/1_My_Progress.py), you'll need to
# ensure that file's logic can read the 'interview_mode' column as well.
# I'm including a simple getter function for session details which you might need for the
# final report logic in AI_Interview_Coach.py.

def get_session_details(interview_id):
    """Retrieves session metadata and all Q&A records for a given interview ID."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row # Allows access by column name
    cursor = conn.cursor()

    # Get session metadata
    cursor.execute("SELECT * FROM interviews WHERE id = ?", (interview_id,))
    session_meta = cursor.fetchone()

    # Get all records for that session
    cursor.execute("SELECT * FROM records WHERE interview_id = ? ORDER BY timestamp", (interview_id,))
    records = cursor.fetchall()

    conn.close()

    # Convert rows to dictionaries for easy consumption
    meta_dict = dict(session_meta) if session_meta else {}
    records_list = [dict(row) for row in records]

    return meta_dict, records_list