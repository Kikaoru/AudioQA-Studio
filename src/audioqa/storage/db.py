"""SQLite project store for library config, classifications, and scan cache."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS assets (
    relative_path TEXT PRIMARY KEY,
    abs_path TEXT NOT NULL,
    size INTEGER,
    mtime_ns INTEGER,
    sha256 TEXT,
    asset_type TEXT,
    suggested_type TEXT,
    suggestion_reason TEXT,
    manual INTEGER DEFAULT 0,
    format TEXT,
    sample_rate INTEGER,
    bit_depth INTEGER,
    channels INTEGER,
    duration_s REAL,
    loudness_lufs REAL,
    peak REAL,
    status TEXT
);
CREATE TABLE IF NOT EXISTS scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    profile_name TEXT,
    file_count INTEGER,
    finding_count INTEGER,
    report_json TEXT
);
CREATE TABLE IF NOT EXISTS repair_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    source TEXT,
    output TEXT,
    actions TEXT,
    params TEXT
);
"""


class ProjectStore:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def set_meta(self, key: str, value: Any) -> None:
        payload = json.dumps(value, ensure_ascii=False)
        self._conn.execute(
            "INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, payload),
        )
        self._conn.commit()

    def get_meta(self, key: str, default: Any = None) -> Any:
        row = self._conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        if row is None:
            return default
        return json.loads(row["value"])

    def upsert_asset(self, record: dict[str, Any]) -> None:
        columns = [
            "relative_path", "abs_path", "size", "mtime_ns", "sha256", "asset_type",
            "suggested_type", "suggestion_reason", "manual", "format", "sample_rate",
            "bit_depth", "channels", "duration_s", "loudness_lufs", "peak", "status",
        ]
        values = [record.get(name) for name in columns]
        placeholders = ",".join("?" for _ in columns)
        updates = ",".join(f"{name}=excluded.{name}" for name in columns if name != "relative_path")
        self._conn.execute(
            f"INSERT INTO assets({','.join(columns)}) VALUES({placeholders}) "
            f"ON CONFLICT(relative_path) DO UPDATE SET {updates}",
            values,
        )
        self._conn.commit()

    def get_asset(self, relative_path: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM assets WHERE relative_path=?", (relative_path,)
        ).fetchone()
        return dict(row) if row else None

    def list_assets(self) -> list[dict[str, Any]]:
        rows = self._conn.execute("SELECT * FROM assets ORDER BY relative_path").fetchall()
        return [dict(row) for row in rows]

    def delete_missing(self, keep: set[str]) -> int:
        existing = {row["relative_path"] for row in self.list_assets()}
        removed = existing - keep
        for path in removed:
            self._conn.execute("DELETE FROM assets WHERE relative_path=?", (path,))
        self._conn.commit()
        return len(removed)

    def save_scan(self, report: dict[str, Any], profile_name: str | None = None) -> int:
        cursor = self._conn.execute(
            "INSERT INTO scans(created_at, profile_name, file_count, finding_count, report_json) "
            "VALUES(?,?,?,?,?)",
            (
                datetime.now(timezone.utc).isoformat(),
                profile_name,
                int(report.get("file_count") or 0),
                int(report.get("finding_count") or 0),
                json.dumps(report, ensure_ascii=False),
            ),
        )
        self._conn.commit()
        return int(cursor.lastrowid)

    def last_scan(self) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM scans ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        data = dict(row)
        data["report"] = json.loads(data.pop("report_json"))
        return data

    def add_repair_history(self, source: str, output: str | None, actions: list, params: dict) -> None:
        self._conn.execute(
            "INSERT INTO repair_history(created_at, source, output, actions, params) VALUES(?,?,?,?,?)",
            (
                datetime.now(timezone.utc).isoformat(),
                source,
                output,
                json.dumps(actions, ensure_ascii=False),
                json.dumps(params, ensure_ascii=False),
            ),
        )
        self._conn.commit()

    def repair_history(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM repair_history ORDER BY id DESC"
        ).fetchall()
        items = []
        for row in rows:
            item = dict(row)
            item["actions"] = json.loads(item["actions"] or "[]")
            item["params"] = json.loads(item["params"] or "{}")
            items.append(item)
        return items
