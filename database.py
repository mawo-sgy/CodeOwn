import sqlite3
from datetime import datetime, timezone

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
    conn.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            question TEXT NOT NULL,
            user_answer TEXT NOT NULL,
            feedback TEXT NOT NULL,
            score TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS skipped_concepts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            concept TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS research (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            concept TEXT NOT NULL,
            question_text TEXT NOT NULL,
            resource_url TEXT NOT NULL,
            look_for TEXT NOT NULL,
            user_response TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS history_summaries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL UNIQUE,
            summary TEXT NOT NULL,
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
         datetime.now(timezone.utc).isoformat())
    )
    conn.commit()
    conn.close()


def get_analysis_for_session(session_id):
    conn = get_db()
    row = conn.execute(
        "SELECT summary, concepts, estimated_questions FROM analysis WHERE session_id = ?",
        (session_id,)
    ).fetchone()
    conn.close()
    if not row:
        return None
    return {
        "summary": row["summary"],
        "concepts": row["concepts"],
        "estimated_questions": row["estimated_questions"],
    }


def save_question(session_id, question, user_answer, feedback, score):
    conn = get_db()
    conn.execute(
        """INSERT INTO questions
           (session_id, question, user_answer, feedback, score, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (session_id, question, user_answer, feedback, score,
         datetime.now(timezone.utc).isoformat())
    )
    conn.commit()
    conn.close()


def save_skip(session_id, concept):
    conn = get_db()
    conn.execute(
        "INSERT INTO skipped_concepts (session_id, concept, created_at) VALUES (?, ?, ?)",
        (session_id, concept, datetime.now(timezone.utc).isoformat())
    )
    conn.commit()
    conn.close()


def save_research(session_id, concept, question_text, resource_url, look_for):
    conn = get_db()
    cur = conn.execute(
        """INSERT INTO research
           (session_id, concept, question_text, resource_url, look_for, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (session_id, concept, question_text, resource_url, look_for,
         datetime.now(timezone.utc).isoformat())
    )
    research_id = cur.lastrowid
    conn.commit()
    conn.close()
    return research_id


def update_research_response(research_id, user_response):
    conn = get_db()
    conn.execute(
        "UPDATE research SET user_response = ? WHERE id = ?",
        (user_response, research_id)
    )
    conn.commit()
    conn.close()


def create_session(project_name):
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO sessions (project_name, created_at) VALUES (?, ?)",
        (project_name, datetime.now(timezone.utc).isoformat())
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


def save_history_summary(session_id, summary):
    conn = get_db()
    conn.execute(
        """INSERT OR REPLACE INTO history_summaries (session_id, summary, created_at)
           VALUES (?, ?, ?)""",
        (session_id, summary, datetime.now(timezone.utc).isoformat())
    )
    conn.commit()
    conn.close()


def get_history_summary(session_id):
    conn = get_db()
    row = conn.execute(
        "SELECT summary FROM history_summaries WHERE session_id = ?", (session_id,)
    ).fetchone()
    conn.close()
    return row["summary"] if row else None
