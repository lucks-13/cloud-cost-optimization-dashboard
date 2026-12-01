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
        by_day[day] = round(by_day.get(day, 0.0) + rec["cost"], 2)
    total_observed = sum(by_day.values())
    unique_days = len(by_day)
    avg_daily = round