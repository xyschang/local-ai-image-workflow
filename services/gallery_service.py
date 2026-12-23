"""SQLite 圖庫：生成結果與選項快照一起入庫，可搜尋/星標/刪除/一鍵回填。"""
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path


class Gallery:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._conn() as c:
            c.execute(
                """CREATE TABLE IF NOT EXISTS generations(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT, image TEXT, prompt TEXT, negative TEXT,
                options_json TEXT, mode TEXT, favorite INTEGER DEFAULT 0)"""
            )

    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def add(self, image, prompt, negative, selection, mode):
        with self._lock, self._conn() as c:
            cur = c.execute(
                "INSERT INTO generations(created_at,image,prompt,negative,options_json,mode)"
                " VALUES(?,?,?,?,?,?)",
                (datetime.now(timezone.utc).isoformat(), image, prompt, negative,
                 json.dumps(selection, ensure_ascii=False), mode),
            )
            return cur.lastrowid

    def list(self, query="", favorites_only=False, limit=60):
        sql = "SELECT * FROM generations WHERE 1=1"
        args = []
        if query:
            sql += " AND (prompt LIKE ? OR options_json LIKE ?)"
            args += [f"%{query}%", f"%{query}%"]
        if favorites_only:
            sql += " AND favorite=1"
        sql += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        with self._conn() as c:
            return [self._row(r) for r in c.execute(sql, args)]

    def get(self, gen_id):
        with self._conn() as c:
            r = c.execute("SELECT * FROM generations WHERE id=?", (gen_id,)).fetchone()
            return self._row(r) if r else None

    def toggle_favorite(self, gen_id):
        with self._lock, self._conn() as c:
            c.execute("UPDATE generations SET favorite=1-favorite WHERE id=?", (gen_id,))
        return self.get(gen_id)

    def delete(self, gen_id):
        with self._lock, self._conn() as c:
            cur = c.execute("DELETE FROM generations WHERE id=?", (gen_id,))
            return cur.rowcount > 0

    @staticmethod
    def _row(r):
        d = dict(r)
        d["options"] = json.loads(d.pop("options_json") or "{}")
        d["favorite"] = bool(d["favorite"])
        return d
