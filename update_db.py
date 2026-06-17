import sqlite3

DB_FILE = "interview_log.db"

def update_schema():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    try:
        # Check if the column already exists (to prevent errors if run multiple times)
        cursor.execute("SELECT interview_mode FROM interviews LIMIT 1")
        print("Schema already updated.")
    except sqlite3.OperationalError:
        # Add the new column
        cursor.execute("ALTER TABLE interviews ADD COLUMN interview_mode TEXT DEFAULT 'Standard Mix'")
        conn.commit()
        print("Schema updated successfully. Added 'interview_mode' column.")
    conn.close()

if __name__ == "__main__":
    update_schema()