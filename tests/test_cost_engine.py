import unittest
from dashboard.normalize import normalize_aws_record, normalize_azure_record,normalize_gcp_record
from dashboard.loader import summarize_costs
from dashboard.optimizer import find_idle_resources
from dashboard.forecast import forecast_monthly_spend

class TestCostEngine(unittest.TestCase):
    def test_negative_cost_raises(self):
        with self.assertRaises(ValueError):
            normalize_aws_record({
                "product_code" : "AmazonEC2",
                "line_item_usage_start_date" : "2026-11-01T00:00:00Z"
                "line_item_unblended_"
            })