from loader import load_normalized_costs, summarize_costs
from optimizer import find_idle_resources
from forecast import forecast_monthly_spend

def print_report() -> None:
    records = load_normalized_costs()
    summary = summarize_costs(records)
    idle = find_idle_resources(records)
    forecast = forecast_monthly_spend(records)
    print("--- Cloud Cost Summary ---")
    print(f"Total Spend : ${summary['total_cost']:.2f} ({summary['record_count']} records)")
    print(f"By Provider : {summary['by_provider']}")
    print("\n--- Idle Resource Alerts ---")
    if not idle:
        print("None found")
    for i in idle:
        print(f"- [{i['provider'].upper()}] {i['service']} (${i['cost']:.2f}) -> {i['reason']}")
    print("\n--- Monthly Forecast ---")
    print(f"Observed Days : {forecast['unique_days']} | Avg Daily : ${forecast['avg_daily_cost']:.2f} | Projected ( 30 days ) : ${forecast['projected_monthly_cost']:.2f}")

if __name__ == "__main__":
    print_report()