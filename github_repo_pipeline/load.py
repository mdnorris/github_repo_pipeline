"""Store dated snapshots in SQLite and export them to CSV."""

import csv
import sqlite3
from contextlib import closing
from importlib.resources import files
from pathlib import Path

SQL = files(__package__) / "sql"


def connect(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript((SQL / "schema.sql").read_text(encoding="utf-8"))
    return connection


def save_snapshot(connection, snapshot_date, records):
    """Save one owner's repositories, replacing any snapshot from the same day."""
    if not records:
        return 0
    owner = records[0][0]["owner"]
    with connection:  # One transaction, so a failure keeps the earlier snapshot.
        connection.execute(
            "DELETE FROM repositories WHERE snapshot_date = ? AND owner = ?",
            (snapshot_date, owner),
        )
        for row, topics in records:
            values = {"snapshot_date": snapshot_date, **row}
            columns = ", ".join(values)
            marks = ", ".join(f":{column}" for column in values)
            connection.execute(f"INSERT INTO repositories ({columns}) VALUES ({marks})", values)
            connection.executemany(
                "INSERT INTO topics (snapshot_date, repo_id, topic) VALUES (?, ?, ?)",
                [(snapshot_date, row["repo_id"], topic) for topic in topics],
            )
    return len(records)


def run_query(connection, name, owner):
    """Run a query from the sql folder and return (column names, rows)."""
    text = (SQL / f"{name}.sql").read_text(encoding="utf-8")
    with closing(connection.execute(text, {"owner": owner})) as cursor:
        return [column[0] for column in cursor.description], cursor.fetchall()


def export_csv(connection, owner, path):
    """Write the owner's latest snapshot to a CSV file."""
    columns, rows = run_query(connection, "latest", owner)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)
    return len(rows)
