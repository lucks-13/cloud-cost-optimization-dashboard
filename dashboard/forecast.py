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
    avg_daily = round(total_observed / unique_days, 2)
    projected = round(avg_daily * days_in_month, 2)
    return {
        "unique_days" : unique_days,
        "avg_daily_cost" : avg_daily,
        "projected_monthly_cost" : projected
    }

def detect_spend_anomalies(records : list[dict], spike_multiplier : float = 1.5) -> list[dict]:
    if not records:
        return []
    by_day : dict[str, float] = {}
    for rec in records:
        day = rec["date"]
        by_day[day] = round(by_day.get(day, 0.0) + float(rec["cost"]), 2)
    if len(by_day) < 2:
        return []
    avg_daily = sum(by_day.values()) / len(by_day)
    threshold = avg_daily * spike_multiplier
    anomalies : list[dict] = []
    for day, daily_cost in by_day.items():
        if daily_cost > threshold:
            anomalies.append({
                "date" : day,
                "daily_cost" : round(daily_cost, 2),
                "avg_daily_cost" : round(avg_daily, 2),
                "reason" : f"Daily spend (${round(daily_cost, 2):.2f}) exceeded {spike_multiplier} x average (${round(avg_daily, 2):.2f})"
            })
    return anomalies

def evaluate_budget(summary : dict, forecast : dict, monthly_budget : float = 1500.0, alert_ratio : float = 0.8) -> dict:
    total_cost = float(summary.get("total_cost", 0.0))
    projected_monthly = float(forecast.get("projected_monthly_cost", 0.0))
    warning_threshold = round(monthly_budget * alert_ratio, 2)
    over_budget = projected_monthly > monthly_budget
    near_budget = (not over_budget) and (projected_monthly >= warning_threshold)
    utilization_pct = round((projected_monthly / monthly_budget) * 100, 1) if monthly_budget > 0 else 0.0
    if over_budget:
        status = "exceeded"
        message = f"Projected 30-day spend (${projected_monthly:.2f}) exceeds monthly budget (${monthly_budget:.2f})"
    elif near_budget:
        status = "warning"
        message = f"Projected 30-day spend (${projected_monthly:.2f}) reached {utilization_pct}% of budget (${monthly_budget:.2f})"
    else:
        status = "ok"
        message = f"Projected 30-day spend (${projected_monthly:.2f}) is within monthly budget (${monthly_budget:.2f})"
    return {
        "monthly_budget" : round(monthly_budget, 2),
        "current_spend" : round(total_cost, 2),
        "projected_monthly_cost" : round(projected_monthly, 2),
        "utilization_pct" : utilization_pct,
        "status" : status,
        "message" : message
    }

if __name__ == "__main__":
    records = load_normalized_costs()
    print("Forecast : ", forecast_monthly_spend(records))
    print("Anomalies : ", detect_spend_anomalies(records))