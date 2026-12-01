import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from forecast import forecast_monthly_spend
from loader import load_normalized_costs, summarize_costs
from optimizer import find_idle_resources
from storage import fetch_records, init_db, save_records

def get_dashboard_payload(provider : str | None = None) -> dict:
    init_db()
    records = fetch_records(provider = provider)
    if not records and not provider:
        save_records(load_normalized_costs())
        records = fetch_records()
    return 