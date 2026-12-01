import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from forecast import forecast_monthly_spend
from loader import load_normalized_costs, summarize_costs
from optimizer import find_idle_resources
