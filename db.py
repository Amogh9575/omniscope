import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

DB_PATH = Path(__file__).with_name("worldscope.db")


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_db() -> None:
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                domains TEXT NOT NULL,
                report TEXT NOT NULL,
                sources TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                domain TEXT NOT NULL,
                topic TEXT NOT NULL,
                n_sources INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )


def save_report(
    topic: str,
    domains: list[str],
    report: str,
    sources: list[dict[str, Any]],
) -> int:
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO reports (topic, domains, report, sources, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                topic,
                json.dumps(domains, ensure_ascii=False),
                report,
                json.dumps(sources, ensure_ascii=False),
                created_at,
            ),
        )
        return int(cursor.lastrowid)


def get_reports(limit: int = 100) -> list[dict[str, Any]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM reports ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    reports = []
    for row in rows:
        report = dict(row)
        report["domains"] = json.loads(report["domains"])
        report["sources"] = json.loads(report["sources"])
        reports.append(report)
    return reports


def save_activity(domain: str, topic: str, n_sources: int) -> int:
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO activity (domain, topic, n_sources, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (domain, topic, n_sources, created_at),
        )
        return int(cursor.lastrowid)


def get_activity(limit: int = 500) -> list[dict[str, Any]]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM activity ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]
