from datetime import datetime, timezone
from loader import load_normalized_costs, summarize_costs
from storage import fetch_records, init_db, save_records

def run_sync_job(seed : bool = True) -> dict:
    init_db()
    existing = fetch_records()
    records = load_normalized_costs()
    inserted = 0
    if not seed or not existing:
        inserted = save_records(records)
    all_records = fetch_records()
    summary = summarize_costs(all_records)
    return {
        "synced_at" : datetime.now(timezone.utc).isoformat(),
        "inserted_records" : inserted,
        "total_records_in_db" : summary["record_count"],
        "total_spend" : summary["total_cost"]
    }

if __name__ == "__main__":
    result = run_sync_job()
    print("Sync Job Result : ", result)