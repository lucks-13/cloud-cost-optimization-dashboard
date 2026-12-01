def normalize_aws_record(row : dict) -> dict:
    cost = float(row["line_item_unblended_cost"])
    if cost < 0:
        raise ValueError("Cost cannot be negative")
    service = str(row["product_code"]).strip()
    if not service:
        raise ValueError("Service name cannot be empty")
    return {
        "provider" : "aws",
        "service" : service,
        "region" : str(row.get("product_region") or "global").strip(),
        "date" : str(row["line_item_usage_start_date"])[:10],
        "cost" : cost,
        "resource_id" : str(row.get("line_item_resource_id") or "").strip(),
        "cpu_percent" : row.get("avg_cpu_percent")
    }

def normalize_azure_record(row : dict) -> dict:
    cost = float(row["Cost"])
    if cost < 0:
        raise ValueError("Cost cannot be negative")
    service = str(row["ServiceName"]).strip()
    if not service:
        raise ValueError("Service name cannot be empty")
    return {
        "provider" : "azure",
        "service" : service,
        "region" : str(row.get("ResourceLocation") or "global").strip(),
        "date" : str(row["Date"])[:10],
        "cost" : cost,
        "resource_id" : str(row.get("ResourceId") or "").strip(),
        "cpu_percent" : row.get("avg_cpu_percent")
    }

def normalize_gcp_record(row : dict) -> dict:
    cost = float(row["cost"])
    if cost < 0:
        raise ValueError("Cost cannot be negative")
    service_info = row.get("service") or {}
    service = str(service_info.get("description") or "").strip()
    if not service:
        raise ValueError("Service name cannot be empty")
    location_info = row.get("location") or {}
    resource_info = row.get("resource") or {}
    return {
        "provider" : "gcp",
        "service" : service,
        "region" : str(location_info.get("region") or "global").strip(),
        "date" : str(row["usage_start_time"])[:10],
        "cost" : cost,
        "resource_id" : str(resource_info.get("name") or "").strip(),
        "cpu_percent" : row.get("avg_cpu_percent")
    }