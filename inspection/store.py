"""SQLite persistence for inspection results and reviewer decisions."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class Store:
    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS inspections (
                id TEXT PRIMARY KEY, created TEXT NOT NULL, result TEXT NOT NULL,
                image BLOB NOT NULL, decision TEXT NOT NULL DEFAULT 'pending',
                note TEXT NOT NULL DEFAULT '')""")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def save(self, result, image):
        ident = str(uuid4())
        created = datetime.now(timezone.utc).isoformat()
        with self.connect() as db:
            db.execute("INSERT INTO inspections(id, created, result, image) VALUES(?,?,?,?)",
                       (ident, created, json.dumps(result), image))
        return self.get(ident)

    def get(self, ident):
        with self.connect() as db:
            row = db.execute("SELECT id, created, result, decision, note FROM inspections WHERE id=?",
                             (ident,)).fetchone()
        if row is None:
            return None
        return {"id": row["id"], "created": row["created"], **json.loads(row["result"]),
                "decision": row["decision"], "note": row["note"]}

    def image(self, ident):
        with self.connect() as db:
            row = db.execute("SELECT image FROM inspections WHERE id=?", (ident,)).fetchone()
        return row["image"] if row else None

    def list(self):
        with self.connect() as db:
            ids = [row["id"] for row in db.execute(
                "SELECT id FROM inspections ORDER BY created DESC LIMIT 100")]
        return [self.get(ident) for ident in ids]

    def review(self, ident, decision, note):
        if decision not in ("approved", "rejected"):
            raise ValueError("Decision must be approved or rejected")
        if not isinstance(note, str) or len(note) > 2000:
            raise ValueError("Note must be at most 2000 characters")
        with self.connect() as db:
            changed = db.execute(
                "UPDATE inspections SET decision=?, note=? WHERE id=? AND decision='pending'",
                (decision, note, ident)).rowcount
        if not changed:
            raise ValueError("Inspection missing or already reviewed")
        return self.get(ident)
