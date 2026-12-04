import gc
import sys
import json
import unittest
import threading
import tempfile
from pathlib import Path

root_dir = Path(__file__).resolve().parent.parent
if str(root_dir / "dashboard") not in sys.path:
    sys.path.insert(0, str(root_dir / "dashboard"))

from urllib.request import urlopen, Request
from urllib.error import HTTPError
from dashboard.server import DashboardHandler, ThreadingHTTPServer
from dashboard.normalize import normalize_aws_record, normalize_azure_record,normalize_gcp_record
from dashboard.loader import summarize_costs
from dashboard.optimizer import find_idle_resources, summarize_rightsizing
from dashboard.forecast import forecast_monthly_spend
from dashboard.k8s_cost import summarize_k8s_costs
from dashboard.optimizer import rec_sizing
from dashboard.forecast import detect_spend_anomalies
from dashboard.storage import fetch_records, init_db, save_records
from dashboard.fastapi_app import app, verify_write_access
from fastapi.testclient import TestClient
from fastapi import HTTPException

class TestCostEngine(unittest.TestCase):
    def test_negative_cost_raises(self):
        with self.assertRaises(ValueError):
            normalize_aws_record({
                "product_code" : "AmazonEC2",
                "line_item_usage_start_date" : "2026-11-01T00:00:00Z",
                "line_item_unblended_cost" : -5.0
            })

    def test_core_pipeline(self):
        records = [
            normalize_aws_record({
                "product_code" : "AmazonEC2",
                "product_region" : "ap-south-1",
                "line_item_usage_start_date" : "2026-11-01T00:00:00Z",
                "line_item_unblended_cost" : 10.0,
                "avg_cpu_percent" : 4.0
            }),
            normalize_azure_record({
                "ServiceName" : "Storage",
                "ResourceLocation" : "eastus",
                "Date" : "2026-11-01",
                "Cost" : 5.0
            }),
            normalize_gcp_record({
                "service" : {"description" : "Compute Engine"},
                "location" : {"region" : "asia-south1"},
                "usage_start_time" : "2026-11-01T00:00:00Z",
                "cost" : 15.0,
                "avg_cpu_percent" : 80.0
            })]
        summary = summarize_costs(records)
        self.assertEqual(summary["total_cost"], 30.0)
        self.assertEqual(summary["record_count"], 3)
        idle = find_idle_resources(records, max_cpu = 10.0)
        self.assertEqual(len(idle), 1)
        self.assertEqual(idle[0]["provider"], "aws")
        forcast = forecast_monthly_spend(records, days_in_month = 30)
        self.assertEqual(forcast["unique_days"], 1)
        self.assertEqual(forcast["avg_daily_cost"], 30.0)
        self.assertEqual(forcast["projected_monthly_cost"], 900.0)

    def test_k8s_rightsizing(self):
        pods = [
            {"namespace" : "payments", "pod" : "api-1", "cost" : 8.0},
            {"namespace" : "payments", "pod" : "worker-1", "cost" : 2.0},
            {"namespace" : "payments", "pod" : "agent-1", "cost" : 5.0}
        ]
        k8s_summary = summarize_k8s_costs(pods)
        self.assertEqual(k8s_summary["total_k8s_cost"], 15.0)
        self.assertEqual(k8s_summary["by_namespace"]["payments"], 15.0)
        self.assertEqual(k8s_summary["pod_count"], 3)
        records = [
            {"provider" : "aws", "service" : "AmazonEC2", "resource_id" : "i-1", "cost" : 10.0, "cpu_percent" : 5.0},
            {"provider" : "gcp", "service" : "Compute Engine", "resource_id" : "gce-1", "cost" : 20.0, "cpu_percent" : 75.0}
        ]
        sizing = rec_sizing(records, target_max_cpu = 25.0, savings_ratio = 0.25)
        self.assertEqual(len(sizing), 1)
        self.assertEqual(sizing[0]["estimated_monthly_savings"], 75.0)

    def test_spend_anomalies(self):
        records = [
            {"date" : "2026-11-01", "cost" : 10.0},
            {"date" : "2026-11-02", "cost" : 10.0},
            {"date" : "2026-11-03", "cost" : 50.0},
        ]
        anomalies = detect_spend_anomalies(records, spike_multiplier = 1.5)
        self.assertEqual(len(anomalies), 1)
        self.assertEqual(anomalies[0]["date"], "2026-11-03")

    def test_job_sync(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_file = Path(tmpdir) / "test_cost.db"
            init_db(db_file)
            sample = [{"provider" : "aws", "service" : "AmazonEC2", "region" : "ap-south-1", "date" : "2026-11-01", "cost" : 10.0, "resource_id" : "i-1", "cpu_percent" : 5.0}]
            save_records(sample, db_file)
            rows = fetch_records(db_file)
            self.assertEqual(len(rows), 1)
            gc.collect()

    def test_export_csv(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), DashboardHandler)
        port = server.server_address[1]
        thread = threading.Thread(target = server.serve_forever, daemon = True)
        thread.start()
        try:
            with urlopen(f"http://127.0.0.1:{port}/api/export.csv", timeout = 5) as resp:
                self.assertEqual(resp.status, 200)
                text = resp.read().decode("utf-8")
                lines = [line.strip() for line in text.strip().splitlines()]
                self.assertGreaterEqual(len(lines), 2)
                self.assertIn("provider", lines[0])
                self.assertIn("cost", lines[0])
        finally:
            server.shutdown()
            server.server_close()
            gc.collect()

    def test_post_records(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), DashboardHandler)
        port = server.server_address[1]
        thread = threading.Thread(target = server.serve_forever, daemon = True)
        thread.start()
        try:
            valid_payload = json.dumps({
                "provider" : "aws",
                "service" : "AmazonEC2",
                "region" : "ap-south-1",
                "date" : "2026-11-02",
                "cpu_percent" : 12.5,
                "cost" : 9.50
            }).encode("utf-8")
            req = Request(
                f"http://127.0.0.1:{port}/api/records",
                data = valid_payload,
                headers = {"Content-Type" : "application/json"},
                method = "POST"
            )
            with urlopen(req, timeout = 5) as resp:
                self.assertEqual(resp.status, 201)
                body = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(body["saved"]["service"], "AmazonEC2")
            bad_payload = json.dumps({
                "provider" : "aws",
                "service" : "AmazonEC2",
                "region" : "ap-south-1",
                "date" : "2026-11-02",
                "cost" : -1.0
            }).encode("utf-8")
            bad_req = Request(
                f"http://127.0.0.1:{port}/api/records",
                data = bad_payload,
                headers = {"Content-Type" : "application/json"},
                method = "POST"
            )
            with self.assertRaises(HTTPError) as ctx:
                urlopen(bad_req, timeout = 5)
            self.assertEqual(ctx.exception.code, 400)
        finally:
            server.shutdown()
            server.server_close()
            gc.collect()

    def test_health_metrics(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), DashboardHandler)
        port = server.server_address[1]
        thread = threading.Thread(target = server.serve_forever, daemon = True)
        thread.start()
        try:
            with urlopen(f"http://127.0.0.1:{port}/health", timeout = 5) as resp:
                self.assertEqual(resp.status, 200)
                health_data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(health_data["status"], "ok")
            with urlopen(f"http://127.0.0.1:{port}/metrics", timeout = 5) as resp:
                self.assertEqual(resp.status, 200)
                metrics_text = resp.read().decode("utf-8")
                self.assertIn("cloud_cost_total_usd", metrics_text)
                self.assertIn("k8s_cost_total_usd", metrics_text)
        finally:
            server.shutdown()
            server.server_close()
            gc.collect()

    def test_dashboard_provider_filter(self):
        server =  ThreadingHTTPServer(("127.0.0.1", 0), DashboardHandler)
        port = server.server_address[1]
        thread = threading.Thread(target = server.serve_forever, daemon = True)
        thread.start()
        try:
            with urlopen(f"http://127.0.0.1:{port}/api/dashboard?provider=aws", timeout = 5) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertGreaterEqual(len(data["records"]), 1)
                for rec in data["records"]:
                    self.assertEqual(rec["provider"], "aws")
        finally:
            server.shutdown()
            server.server_close()
            gc.collect()

    def test_rightsizing_summary_and_regions(self):
        records = [
            {"provider" : "aws", "service" : "AmazonEC2", "region" : "ap-south-1", "date" : "2026-11-01", "cost" : 10.0, "cpu_percent" : 5.0},
            {"provider" : "gcp", "service" : "Compute Engine", "region" : "asia-south1", "date" : "2026-11-01", "cost" : 20.0, "cpu_percent" : 75.0}
        ]
        summary = summarize_costs(records)
        self.assertEqual(summary["by_region"]["asia-south1"], 20.0)
        self.assertEqual(summary["by_region"]["ap-south-1"], 10.0)
        sizing = rec_sizing(records, target_max_cpu = 25.0, savings_ratio = 0.25)
        rs_summary = summarize_rightsizing(sizing)
        self.assertEqual(rs_summary["recommendation_count"], 1)
        self.assertEqual(rs_summary["total_estimated_monthly_savings"], 75.0)

    def test_delete_record(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), DashboardHandler)
        port = server.server_address[1]
        thread = threading.Thread(target = server.serve_forever, daemon = True)
        thread.start()
        try:
            payload = json.dumps({
                "provider" : "gcp",
                "service" : "Cloud Storage",
                "region" : "asia-south1",
                "date" : "2026-11-02",
                "cpu_percent" : 2.0,
                "cost" : 4.50
            }).encode("utf-8")
            post_req = Request(f"http://127.0.0.1:{port}/api/records", data = payload, headers = {"Content-Type" : "application/json"}, method = "POST")
            with urlopen(post_req, timeout = 5):
                pass
            with urlopen(f"http://127.0.0.1:{port}/api/dashboard?provider=gcp", timeout = 5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                target = next((r for r in data["records"] if r["cost"] == 4.50 and r["date"] == "2026-11-02"), None)
            missing_req = Request(f"http://127.0.0.1:{port}/api/records/999999999", method = "DELETE")
            with self.assertRaises(HTTPError) as ctx:
                urlopen(missing_req, timeout = 5)
            self.assertEqual(ctx.exception.code, 404)
            self.assertIsNotNone(target)
            del_req = Request(f"http://127.0.0.1:{port}/api/records/{target['id']}", method = "DELETE")
            with urlopen(del_req, timeout = 5) as del_resp:
                self.assertEqual(del_resp.status, 200)
                del_body = json.loads(del_resp.read().decode("utf-8"))
                self.assertEqual(del_body["deleted_id"], target["id"])
        finally:
            server.shutdown()
            server.server_close()
            gc.collect()

    def test_fastapi_user_db_url_routing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            custom_db = str(Path(tmpdir) / "user_custom.db")
            headers = {"X-User-Db-Url" : custom_db}
            client = TestClient(app)
            post_resp = client.post(
                "/api/records",
                json = {
                    "provider" : "aws",
                    "service" : "AmazonEC2",
                    "region" : "ap-south-1",
                    "date" : "2026-11-05",
                    "cpu_percent" : 6.5,
                    "cost" : 12.0
                },
                headers = headers
            )
            self.assertEqual(post_resp.status_code, 201)
            dash_resp = client.get("/api/dashboard", headers = headers)
            self.assertEqual(dash_resp.status_code, 200)
            dash_data = dash_resp.json()
            matching = [r for r in dash_data["records"] if r["date"] == "2026-11-05" and r["cost"] == 12.0]
            self.assertEqual(len(matching), 1)
            record_id = matching[0]["id"]
            csv_resp = client.get("/api/export.csv", headers = headers)
            self.assertEqual(csv_resp.status_code, 200)
            self.assertIn("2026-11-05", csv_resp.text)
            del_resp = client.delete(f"/api/records/{record_id}", headers = headers)
            self.assertEqual(del_resp.status_code, 200)
            self.assertEqual(del_resp.json()["deleted_id"], record_id)

    def test_owner_key(self):
        import os
        old_key = os.environ.get("OWNER_API_KEY")
        try:
            os.environ["OWNER_API_KEY"] = "secret-owner-key"
            verify_write_access("secret-owner-key", None)
            verify_write_access(None, "sqlite:///custom.db")
            with self.assertRaises(HTTPException) as ctx:
                verify_write_access("wrong-key", None)
            self.assertEqual(ctx.exception.status_code, 403)
        finally:
            if old_key is None:
                os.environ.pop("OWNER_API_KEY", None)
            else:
                os.environ["OWNER_API_KEY"] = old_key

    def test_api_user_db_url(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            custom_db = str(Path(tmpdir) / "user_custom.db")
            headers = {"X-User-Db-Url" : custom_db}
            with TestClient(app) as client:
                post_resp = client.post(
                    "/api/records",
                    json = {
                        "provider" : "aws",
                        "service" : "AmazonEC2",
                        "region" : "ap-south-1",
                        "date" : "2026-11-05",
                        "cpu_percent" : 6.5,
                        "cost" : 12.0
                    },
                    headers = headers
                )
                self.assertEqual(post_resp.status_code, 201)
                dash_resp = client.get("/api/dashboard", headers = headers)
                self.assertEqual(dash_resp.status_code, 200)
                dash_data = dash_resp.json()
                matching = [r for r in dash_data["records"] if r["date"] == "2026-11-05" and r["cost"] == 12.0]
                self.assertEqual(len(matching), 1)
                record_id = matching[0]["id"]
                csv_resp = client.get("/api/export.csv", headers = headers)
                self.assertEqual(csv_resp.status_code, 200)
                self.assertIn("2026-11-05", csv_resp.text)
                del_resp = client.delete(f"/api/records/{record_id}", headers = headers)
                self.assertEqual(del_resp.status_code, 200)
                self.assertEqual(del_resp.json()["deleted_id"], record_id)
            gc.collect()

if __name__ == "__main__":
    unittest.main()