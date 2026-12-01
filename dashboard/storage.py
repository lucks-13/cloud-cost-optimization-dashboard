import sqlite3
from pathlib import Path
from loader import load_normalized_costs

base_dir = Path(__file__).resolve().parent.parent
default_db = base_dir / "cost_data.db"

def init_db(db_path : Path = default_db) -> None:
    