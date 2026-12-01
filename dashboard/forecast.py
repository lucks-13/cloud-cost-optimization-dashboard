from loader import load_normalized_costs

def forecast_monthly_spend(records : list[dict], days_in_month : int = 30) -> dict:
    if not records:
        return {
            "unique_days" : 0,
            "avg_daily_cost" : 0.0,
            "projected_monthly_cost" : 0.0
        }
    by_day : dict[str, float] = {}
    for rec in records:
        day = rec["date"]
        by_day[day] = 