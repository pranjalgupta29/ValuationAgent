import sqlite3
from pathlib import Path
from datetime import datetime
from typing import Optional

DB_PATH = Path("checkpoints.db")


def _init():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS checkpoints (
                ticker TEXT PRIMARY KEY,
                price  REAL NOT NULL,
                date   TEXT NOT NULL,
                note   TEXT DEFAULT ''
            )
        """)


def set_checkpoint(ticker: str, price: float, note: str = "") -> None:
    _init()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO checkpoints (ticker, price, date, note) VALUES (?, ?, ?, ?)
            ON CONFLICT(ticker) DO UPDATE SET
                price = excluded.price,
                date  = excluded.date,
                note  = excluded.note
            """,
            (ticker, price, datetime.now().strftime("%Y-%m-%d"), note),
        )


def get_checkpoint(ticker: str) -> Optional[dict]:
    _init()
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT ticker, price, date, note FROM checkpoints WHERE ticker = ?",
            (ticker,),
        ).fetchone()
    return {"ticker": row[0], "price": row[1], "date": row[2], "note": row[3]} if row else None


def delete_checkpoint(ticker: str) -> None:
    _init()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM checkpoints WHERE ticker = ?", (ticker,))


def all_checkpoints() -> list:
    _init()
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT ticker, price, date, note FROM checkpoints ORDER BY date DESC"
        ).fetchall()
    return [{"ticker": r[0], "price": r[1], "date": r[2], "note": r[3]} for r in rows]
