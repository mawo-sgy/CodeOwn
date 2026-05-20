import sqlite3
from datetime import datetime

DB_PATH = "codeown.db"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_name TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            content TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS analysis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL UNIQUE,
            summary TEXT NOT NULL,
            concepts TEXT NOT NULL,
            estimated_questions INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id)
        )
    """)
    conn.commit()
    conn.close()


def get_files_for_session(session_id):
    conn = get_db()
    rows = conn.execute(
        "SELECT filename, content FROM files WHERE session_id = ?", (session_id,)
    ).fetchall()
    conn.close()
    return [{"filename": r["filename"], "content": r["content"]} for r in rows]


def save_analysis(session_id, summary, concepts_json, estimated_questions):
    conn = get_db()
    conn.execute(
        """INSERT OR REPLACE INTO analysis
           (session_id, summary, concepts, estimated_questions, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        (session_id, summary, concepts_json, estimated_questions,
         datetime.utcnow().isoformat())
    )
    conn.commit()
    conn.close()


def create_session(project_name):
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO sessions (project_name, created_at) VALUES (?, ?)",
        (project_name, datetime.utcnow().isoformat())
    )
    session_id = cur.lastrowid
    conn.commit()
    conn.close()
    return session_id


def save_file(session_id, filename, content):
    conn = get_db()
    conn.execute(
        "INSERT INTO files (session_id, filename, content) VALUES (?, ?, ?)",
        (session_id, filename, content)
    )
    conn.commit()
    conn.close()
