from loader import load_normalized_costs

def forecast_monthly_spend(records : list[dict], days_in_month : int = 30) -> dict:
    if not records:
        return {
            "unique_days" : 0,
            "avg_daily_cost" : 
        }