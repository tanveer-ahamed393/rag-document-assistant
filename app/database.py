from contextlib import contextmanager
import json
import sqlite3
from pathlib import Path
from app import config


@contextmanager
def _connect():
    db_path = Path(config.DATABASE_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def initialize_database():
    with _connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                document_id INTEGER NOT NULL,
                page_number INTEGER NOT NULL,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                embedding TEXT NOT NULL,
                FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
            )
        """)
        conn.execute("PRAGMA foreign_keys = ON")

def add_document(filename, chunks):
    with _connect() as conn:
        cur = conn.execute("INSERT INTO documents(filename) VALUES (?)", (filename,))
        document_id = cur.lastrowid
        conn.executemany(
            """INSERT INTO chunks(document_id, page_number, chunk_index, content, embedding)
               VALUES (?, ?, ?, ?, ?)""",
            [
                (document_id, item["page_number"], item["chunk_index"],
                 item["content"], json.dumps(item["embedding"]))
                for item in chunks
            ],
        )
        return document_id

def list_documents():
    with _connect() as conn:
        rows = conn.execute("""
            SELECT d.id, d.filename, d.uploaded_at, COUNT(c.id) AS chunk_count
            FROM documents d LEFT JOIN chunks c ON c.document_id = d.id
            GROUP BY d.id ORDER BY d.id DESC
        """).fetchall()
        return [dict(row) for row in rows]

def get_all_chunks():
    with _connect() as conn:
        rows = conn.execute("""
            SELECT c.id, c.document_id, c.page_number, c.chunk_index,
                   c.content, c.embedding, d.filename
            FROM chunks c JOIN documents d ON d.id = c.document_id
        """).fetchall()
        return [
            {**dict(row), "embedding": json.loads(row["embedding"])}
            for row in rows
        ]

def delete_document(document_id):
    with _connect() as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
        cur = conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
        return cur.rowcount > 0
