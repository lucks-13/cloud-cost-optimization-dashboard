import os
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from forecast import forecast_monthly_spend, detect_spend_anomalies, evaluate_budget
from k8s_cost import load_k8s_costs, summarize_k8s_costs
from loader import load_normalized_costs, summarize_costs
from optimizer import find_idle_resources, rec_sizing, summarize_rightsizing
from storage import fetch_records, init_db, save_records, delete_record, default_db

base_dir = Path(__file__).resolve().parent.parent
f_dir = base_dir / "frontend"

def load_env_file(env_path : Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding = "utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        os.environ.setdefault(key, val)
load_env_file(base_dir / ".env")

def env_float(key : str, default : float) -> float:
    raw = os.environ.get(key)
    if raw is None or not raw.strip():
        return default
    return float(raw.strip())

def get_dashboard_payload(provider : str | None = None, db_path : Path | str = default_db) -> dict:
    init_db(db_path)
    records = fetch_records(db_path = db_path, provider = provider)
    if not records and not provider:
        save_records(load_normalized_costs(), db_path = db_path)
        records = fetch_records(db_path = db_path)
    idle_cpu = env_float("idle_cpu_threshold", env_float("idle_cpu_threshold", 10.0))
    rightsize_cpu = env_float("rightsize_cpu_threshold", env_float("rightsize_cpu_threshold", 25.0))
    anomaly_mult = env_float("anomaly_multiplier", env_float("anomaly_multiplier", 1.5))
    k8s_pods = load_k8s_costs()
    summary = summarize_costs(records)
    forecast = forecast_monthly_spend(records)
    rightsizing = rec_sizing(records, target_max_cpu = rightsize_cpu)
    return {
        "summary" : summary,
        "idle_resources" : find_idle_resources(records, max_cpu = idle_cpu),
        "forecast" : forecast,
        "budget" : evaluate_budget(summary, forecast),
        "anomalies" : detect_spend_anomalies(records, spike_multiplier = anomaly_mult),
        "k8s_summary" : summarize_k8s_costs(k8s_pods),
        "rightsizing" : rightsizing,
        "rightsizing_summary" : summarize_rightsizing(rightsizing),
        "records" : records
    }

def validate_api_record(data : dict) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    provider = str(data.get("provider", "")).strip().lower()
    if provider not in {"aws", "azure", "gcp"}:
        raise ValueError("Provider must be aws, azure or gcp")
    service = str(data.get("service", "")).strip()
    if not service:
        raise ValueError("Service name is required")
    region = str(data.get("region") or "global").strip()
    date_str = str(data.get("date", "")).strip()
    if len(date_str) != 10 or date_str[4] != "-" or date_str[7] != "-":
        raise ValueError("Date must be in YYYY - MM --DD format")
    cost = float(data["cost"])
    if cost < 0:
        raise ValueError("Cost cannot be negative")
    cpu_raw = data.get("cpu_percent")
    cpu_percent = None if cpu_raw in (None, "") else float(cpu_raw)
    return {
        "provider" : provider,
        "service" : service,
        "region" : region,
        "date" : date_str,
        "cost" : cost,
        "resource_id" : str(data.get("resource_id") or "").strip(),
        "cpu_percent" : cpu_percent
    }

class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/dashboard":
            query = parse_qs(parsed.query)
            provider_list = query.get("provider")
            provider = provider_list[0] if provider_list else None
            payload = get_dashboard_payload(provider = provider, db_path = self.target_db())
            self.send_json(payload, status = 200)
            return
        if parsed.path in ('/', '/index.html'):
            self.send_file(f_dir / "index.html", "text/html; charset=utf-8")
            return
        if parsed.path == "/health":
            self.send_json({"status" : "ok"}, status = 200)
            return
        if parsed.path == "/metrics":
            payload = get_dashboard_payload()
            summary = payload["summary"]
            k8s = payload["k8s_summary"]
            lines = [
                "# HELP cloud_cost_total_usd Total cloud spend in USD",
                "# TYPE cloud_cost_total_usd gauge",
                f"cloud_cost_total_usd {float(summary['total_cost']):.2f}",
                "# HELP cloud_cost_records_total Total normalized cost records",
                "# TYPE cloud_cost_records_total gauge",
                f"cloud_cost_records_total {int(summary['record_count'])}",
                "# HELP cloud_idle_resources_total Number of idle resource alerts",
                "# TYPE cloud_idle_resources_total gauge",
                f"cloud_idle_resources_total {len(payload['idle_resources'])}",
                "# HELP k8s_cost_total_usd Total Kubernetes pod cost in USD",
                "# TYPE k8s_cost_total_usd gauge",
                f"k8s_cost_total_usd {float(k8s['total_k8s_cost']):.2f}",
            ]
            body = ("\n".join(lines) + "\n").encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset = utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/api/export.csv":
            query = parse_qs(parsed.query)
            provider_list = query.get("provider")
            provider = provider_list[0] if provider_list else None
            payload = get_dashboard_payload(provider = provider, db_path = self.target_db())
            rows = payload["records"]
            header = "id, provider, service, region, date, cpu_percent, cost, resource_id"
            csv_lines = [header]
            for r in rows:
                line = ",".join([
                    str(r.get("id", "")),
                    str(r.get("provider", "")),
                    f"\"{str(r.get('service', '')).replace('\"', '\"\"')}\"",
                    str(r.get("region", "")),
                    str(r.get("date", "")),
                    "" if r.get("cpu_percent") is None else str(r.get("cpu_percent")),
                    str(r.get("cost", "")),
                    f"\"{str(r.get('resource_id', '')).replace('\"', '\"\"')}\""
                ])
                csv_lines.append(line)
            body = ("\n".join(csv_lines) + "\n").encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset = utf-8")
            self.send_header("Content-Disposition", 'attachment; filename = "cost_records.csv"')
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/style.css":
            self.send_file(f_dir / "style.css", "text/css; charset = utf-8")
            return
        if parsed.path == "/script.js":
            self.send_file(f_dir / "script.js", "application/javascript; charset=utf-8")
            return
        self.send_json({"error" : "Not found"}, status = 404)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-User-Api-Key, X-User-Db-Url")
        self.end_headers()

    def verify_write(self) -> None:
        owner_key = os.environ.get("OWNER_API_KEY", "").strip()
        if not owner_key:
            return
        user_db = (self.headers.get("X-User-Db-Url") or "").strip()
        if user_db:
            return
        user_key = (self.headers.get("X-User-Api-Key") or "").strip()
        if user_key == owner_key:
            return
        raise PermissionError("Owner key required to modify hosted data. Switch to Local Storage in the UI or supply your own DB Url.")

    def target_db(self):
        cus = (self.headers.get("X-User-Db-Url") or "").strip()
        return cus if cus else default_db

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/records":
            self.send_json({"error" : "Not found"}, status = 404)
            return
        try:
            self.verify_write()
        except PermissionError as exc:
            self.send_json({"error" : str(exc)}, status = 403)
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
            record = validate_api_record(payload)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            self.send_json({"error" : str(exc)}, status = 400)
            return
        save_records([record], db_path = self.target_db())
        self.send_json({"saved" : record}, status = 201)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) != 3 or parts[0] != "api" or parts[1] != "records":
            self.send_json({"error" : "Not found"}, status = 404)
            return
        try:
            self.verify_write()
        except PermissionError as exc:
            self.send_json({"error" : str(exc)}, status = 403)
            return
        try:
            record_id = int(parts[2])
        except ValueError:
            self.send_json({"error" : "Invalid record id"}, status = 400)
            return
        deleted = delete_record(record_id, db_path = self.target_db())
        if not deleted:
            self.send_json({"error" : "Record not found"}, status = 404)
            return
        self.send_json({"deleted_id" : record_id}, status = 200)

    def send_file(self, file_path : Path, content_type : str) -> None:
        if not file_path.exists():
            self.send_json({"error" : "File not found"}, status = 404)
            return
        body = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data : dict, status : int = 200) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format : str, *args) -> None:
        return

def run_server(host : str | None = None, port : int | None = None) -> None:
    resolved_host = host or os.environ.get("app_host") or os.environ.get("APP_HOST") or "127.0.0.1"
    raw_port = port if port is not None else (os.environ.get("PORT") or os.environ.get("app_port") or os.environ.get("APP_PORT") or "8050")
    resolved_port = int(raw_port)
    server = ThreadingHTTPServer((resolved_host, resolved_port), DashboardHandler)
    print(f"Running API @ http://{resolved_host}:{resolved_port}/api/dashboard ( Ctrl + C to stop )")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped")
    finally:
        server.server_close()

if __name__ == "__main__":
    run_server()