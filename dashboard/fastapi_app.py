from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field
from server import get_dashboard_payload, validate_api_record
from storage import delete_record, save_records

app = FastAPI(title="Cloud Cost Optimization Dashboard API", version = "1.0.0", description = "Multi-cloud cost monitoring, idle / rightsizing optimization, forecasting, anomaly detection, and K8s cost summary.")

app.add_middleware(CORSMiddleware, allow_o=)