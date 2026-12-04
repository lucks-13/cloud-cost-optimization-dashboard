import os
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field
from dashboard.server import get_dashboard_payload, validate_api_record
from dashboard.storage import delete_record, save_records, default_db

app = FastAPI(title="Cloud Cost Optimization Dashboard API", version = "1.0.0", description = "Multi-cloud cost monitoring, idle / rightsizing optimization, forecasting, anomaly detection, and K8s cost summary.")

app.add_middleware(CORSMiddleware, allow_origins = ["*"], allow_credentials = False, allow_methods = ["*"], allow_headers = ["*"])
class  CostRecordIn(BaseModel):
    provider : str = Field(..., examples = ["aws", "azure", "gcp"])
    service : str = Field(..., examples = ["AmazonEC2"])
    region : str = Field(default = "ap-south-1", examples = ["ap-south-1"])
    date : str = Field(..., examples = ["2026-11-02"])
    cost : float = Field(..., ge = 0, examples = [9.50])
    resource_id : str = Field(default = "", examples = ["i-0123456789abcdef0"])
    cpu_percent : float | None = Field(default = None, ge = 0, le = 100, examples = [12.5])

def verify_write_access(x_user_api_key : str | None, x_user_db_url : str | None) -> None:
    owner_key = os.environ.get("OWNER_API_KEY", "").strip()
    if not owner_key:
        return
    if x_user_db_url and x_user_db_url.strip():
        return
    if x_user_api_key and x_user_api_key.strip() == owner_key:
        return
    raise HTTPException(status_code = 403, detail = "Owner key required to modify hosted data. Switch to Local Storage in the UI or supply your own DB URL.")

@app.get("/health")
def health() -> dict:
    return {"status" : "ok"}

@app.get("/metrics", response_class = PlainTextResponse)
def metrics() -> str:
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
    return "\n".join(lines) + "\n"

@app.get("/api/dashboard")
def dashboard(provider : str | None = Query(default = None), x_user_db_url : str | None = Header(default = None)) -> dict:
    return get_dashboard_payload(provider = provider, db_path = target_db(x_user_db_url))

def target_db(x_user_db_url : str | None):
    c = (x_user_db_url or "").strip()
    return c if c else default_db

@app.post("/api/records", status_code = 201)
def create_record(record : CostRecordIn, x_user_api_key : str | None = Header(default = None), x_user_db_url : str | None = Header(default = None)) -> dict:
    verify_write_access(x_user_api_key, x_user_db_url)
    try:
        validated = validate_api_record(record.model_dump())
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code = 400, detail = str(exc)) from exc
    save_records([validated], db_path = target_db(x_user_db_url))
    return {"saved" : validated}

@app.delete("/api/records/{record_id}")
def remove_record(record_id : int, x_user_api_key : str | None = Header(default = None), x_user_db_url :  str | None = Header(default = None)) -> dict:
    verify_write_access(x_user_api_key, x_user_db_url)
    deleted = delete_record(record_id, db_path = target_db(x_user_db_url))
    if not deleted:
        raise HTTPException(status_code = 404, detail = "Record not found")
    return {"deleted_id" : record_id}

@app.get("/api/export.csv")
def export_csv(provider : str | None = Query(default = None), x_user_db_url : str | None = Header(default = None)) -> StreamingResponse:
    payload = get_dashboard_payload(provider = provider, db_path = target_db(x_user_db_url))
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
            f"\"{str(r.get('resource_id', '')).replace('\"', '\"\"')}\"",
        ])
        csv_lines.append(line)
    def _iter():
        yield ("\n".join(csv_lines) + "\n").encode("utf-8")
    return StreamingResponse(_iter(), media_type = "text/csv; charset = utf-8", headers = {"Content-Disposition" : 'attachment; filename = "cost_records.csv"'})