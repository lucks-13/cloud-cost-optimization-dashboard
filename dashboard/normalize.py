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
        ""
    }