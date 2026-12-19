"""用 SQLite 記錄使用者對推薦結果按「喜歡」或「跳過」，並換算成下次推薦的加減分。"""
from __future__ import annotations

import os
import sqlite3
import time
from collections import defaultdict
from pathlib import Path

DB_PATH = Path(os.environ.get("FEEDBACK_DB", Path(__file__).resolve().parent.parent / "feedback.db"))


def _conn(db_path: Path | str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path or DB_PATH)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts REAL NOT NULL,
            place_id TEXT NOT NULL,
            place_name TEXT NOT NULL,
            categories TEXT NOT NULL,
            action TEXT NOT NULL CHECK (action IN ('like', 'skip'))
        )"""
    )
    return conn


def record(stops: list[dict], action: str, db_path=None) -> None:
    with _conn(db_path) as conn:
        conn.executemany(
            "INSERT INTO feedback (ts, place_id, place_name, categories, action) VALUES (?, ?, ?, ?, ?)",
            [(time.time(), s["id"], s["name"], "|".join(s["categories"]), action) for s in stops],
        )


def clear(db_path=None) -> None:
    with _conn(db_path) as conn:
        conn.execute("DELETE FROM feedback")


def history(limit: int = 20, db_path=None) -> list[tuple]:
    with _conn(db_path) as conn:
        return conn.execute(
            "SELECT datetime(ts, 'unixepoch', '+8 hours'), place_name, action FROM feedback ORDER BY ts DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()


def preference_weights(db_path=None) -> tuple[dict[str, float], dict[str, float]]:
    """回傳 (類型加權, 地點加權)。

    - 喜歡：該地點 +1.5，所含類型各 +0.4
    - 跳過：該地點 -3，所含類型各 -0.25
    類型加權限制在 -1.5 ~ +2，避免少數幾次回饋把推薦完全帶偏。
    """
    cat_w: dict[str, float] = defaultdict(float)
    place_w: dict[str, float] = defaultdict(float)
    with _conn(db_path) as conn:
        rows = conn.execute("SELECT place_id, categories, action FROM feedback").fetchall()
    for pid, cats, action in rows:
        if action == "like":
            place_w[pid] += 1.5
            for c in cats.split("|"):
                cat_w[c] += 0.4
        else:
            place_w[pid] -= 3
            for c in cats.split("|"):
                cat_w[c] -= 0.25
    cat_w = {c: max(-1.5, min(2.0, w)) for c, w in cat_w.items()}
    return cat_w, dict(place_w)
