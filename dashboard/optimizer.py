from loader import load_normalized_costs

def find_idle_resources(records : list[dict], max_cpu : float = 10.0) -> list[dict]:
    suggestions : list[dict] = []
    for rec in records:
        cpu = rec.get("cpu_percent")
        if cpu is not None and float(cpu) < max_cpu and rec["cost"] > 0:
            suggestions.append({
                "provider" : rec["provider"],
                "service" : rec["service"],
                "resource_id" : rec.get("resource_id", ""),
                "cost" : rec["cost"],
                "cpu_percent" : float(cpu),
                "reason" : f"Low CPU usage ({float(cpu)}%) below {max_cpu}% threshold"
            })
    return suggestions

def rec_sizing(records : list[dict], target_max_cpu : float = 25.0, savings_ratio : float = 0.25) -> list[dict]:
    suggestions : list[dict] = []
    for rec in records:
        cpu = rec.get("cpu_percent")
        if cpu is not None and float(cpu) < target_max_cpu and float(rec["cost"]) > 0:
            monthly_savings = round(float(rec["cost"]) * 30 * savings_ratio, 2)
            suggestions.append({
                "provider" : rec["provider"],
                "service" : rec["service"],
                "resource_id" : rec.get("resource_id", ""),
                "cost" : rec["cost"],
                "cpu_percent" : float(cpu),
                "estimated_monthly_savings" : monthly_savings,
                "recommandation" : f"Downsize instance tier ( avg CPU {float(cpu)}% below {target_max_cpu}% )"
            })
    return suggestions

def summarize_rightsizing(suggestions : list[dict]) -> dict:
    total_monthly_savings = round(sum(float(item.get("estimated_monthly_savings", 0.0)) for item in suggestions) ,2)
    return {
        "recommendation_count" : len(suggestions),
        "total_estimated_monthly_savings" : total_monthly_savings
    }

if __name__ == "__main__":
    records = load_normalized_costs()
    idle = find_idle_resources(records)
    for i in idle:
        print(i)
    for r in rec_sizing(records):
        print(r)