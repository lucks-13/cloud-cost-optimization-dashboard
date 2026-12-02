from datetime import datetime, timezone
from loader import load_normalized_costs, summarize_costs
from storage import fetch_records, init_db, save_records

def run_sync_job(seed : bool = True) -> d