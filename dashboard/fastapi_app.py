from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field
from server import get_dashboard_payload, validate_api_record
from storage import delete_record, save_records

app = FastAPI(title="Cloud Cost Optimization Dashboard API", version = "1.0.0", description = "Multi-cloud cost monitoring, idle / rightsizing optimization, forecasting, anomaly detection, and K8s cost summary.")

app.add_middleware(CORSMiddleware, allow_origins = ["*"], allow_credentials = False, allow_methods = ["*"], allow_headers = ["*"])
class  CostRecordIn(BaseModel):
    provider : str = Field(..., examples = ["aws", "azure", "gcp"])
    service : str = Field(..., examples = ["AmazonEC2"])
    region : str = Field(default = "ap-south-1", examples = ["ap-south-1"])
    date : str = Field(..., examples = ["2026-11-02"])
    cost = float = Field(..., ge = 0, examples = [9.50])
    resource_id : str = Field(default = "", examples = ["i-0123456789abcdef0"])
    cpu_percent : float | None = Field(default = None, ge = 0, le = 100, examples = [12.5])

@app.get("/health")
def health() -> dict:
    return {"status" : "ok"}