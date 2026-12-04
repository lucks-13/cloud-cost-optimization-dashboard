import os
import sqlite3
from pathlib import Path
from sqlalchemy import create_engine, text
from loader import load_normalized_costs
from contextlib import closing

base_dir = Path(__file__).resolve().parent.parent
default_db = base_dir / "cost_data.db"

def pg_url(db_path : Path | str | None = None) -> str | None:
    raw = db_path if isinstance(db_path, str) else os.environ.get("DATABASE_URL", "").strip()
    if raw.startswith("postgres://"):
        return raw.replace("postgres://", "postgresql+psycopg://", 1)
    if raw.startswith("postgresql://"):
        return raw
    return None

def init_db(db_path : Path | str = default_db) -> None:
    pg = pg_url(db_path)
    if pg:
        engine = create_engine(pg, pool_pre_ping = True)
        with engine.begin() as conn:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS cost_records (
                    id SERIAL PRIMARY KEY,
                    provider TEXT NOT NULL,
                    service TEXT NOT NULL,
                    region TEXT NOT NULL,
                    date TEXT NOT NULL,
                    cost DOUBLE PRECISION NOT NULL,
                    resource_id TEXT,
                    cpu_percent DOUBLE PRECISION
                )
            """))
        return
    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cost_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    provider TEXT NOT NULL,
                    service TEXT NOT NULL,
                    region TEXT NOT NULL,
                    date TEXT NOT NULL,
                    cost REAL NOT NULL,
                    resource_id TEXT,
                    cpu_percent REAL
                )
                """
            )

def save_records(records : list[dict], db_path : Path | str = default_db) -> int:
    init_db(db_path)
    pg = pg_url(db_path)
    if pg:
        rows = [
            {
                "provider" : rec["provider"],
                "service" : rec["service"],
                "region" : rec["region"],
                "date" : rec["date"],
                "cost" : rec["cost"],
                "resource_id" : rec.get("resource_id", ""),
                "cpu_percent" : rec.get("cpu_percent")
            }
            for rec in records
        ]
        engine = create_engine(pg, pool_pre_ping = True)
        with engine.begin() as conn:
            conn.execute(
                text("""
                    INSERT INTO cost_records (provider, service, region, date, cost, resource_id, cpu_percent)
                    VALUES (:provider, :service, :region, :date, :cost, :resource_id, :cpu_percent)
                """),
                rows)
        return len(rows)
    rows = [(rec["provider"], rec["service"], rec["region"], rec["date"], rec["cost"], rec.get("resource_id", ""), rec.get("cpu_percent")) for rec in records]
    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            conn.executemany(
                """
                INSERT INTO cost_records (provider, service, region, date, cost, resource_id, cpu_percent)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                rows
            )
    return len(rows)

def delete_record(record_id : int, db_path : Path | str = default_db) -> bool:
    init_db(db_path)
    pg = pg_url(db_path)
    if pg:
        engine = create_engine(pg, pool_pre_ping = True)
        with engine.begin() as conn:
            res = conn.execute(text("DELETE FROM cost_records WHERE id = :rid"), {"rid": int(record_id)})
            return (res.rowcount or 0) > 0
    with closing(sqlite3.connect(db_path)) as conn:
        with conn:
            cur = conn.execute("DELETE FROM cost_records WHERE id = ?", (int(record_id),))
    return cur.rowcount > 0

def fetch_records(db_path : Path | str = default_db, provider : str | None = None) -> list[dict]:
    init_db(db_path)
    pg = pg_url(db_path)
    if pg:
        engine = create_engine(pg, pool_pre_ping = True)
        with engine.connect() as conn:
            if provider:
                res = conn.execute(
                    text("SELECT * FROM cost_records WHERE provider = :prov ORDER BY id"),
                    {"prov": provider.strip().lower()},
                )
            else:
                res = conn.execute(text("SELECT * FROM cost_records ORDER BY id"))
            return [dict(row._mapping) for row in res]
    with closing(sqlite3.connect(db_path)) as conn:
        conn.row_factory = sqlite3.Row
        if provider:
            rows = conn.execute("SELECT * FROM cost_records WHERE provider = ? ORDER BY id", (provider.strip().lower(), )).fetchall()
        else:
            rows = conn.execute("SELECT * FROM cost_records ORDER BY id").fetchall()
    return [dict(i) for i in rows]

if __name__ == "__main__":
    loaded = load_normalized_costs()
    inserted = save_records(loaded)
    print(f"Saved {inserted} records to {default_db}")
    print("AWS rows in DB : ", len(fetch_records(provider = "aws")))