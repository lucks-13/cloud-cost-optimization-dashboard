import json
from pathlib import Path
from normalize import normalize_aws_record, normalize_azure_record, normalize_gcp_record

base_dir = Path(__file__).resolve().parent.parent
sample_dir = base_dir / "sample_data"

def load_json(file_path : Path) -> list[dict]:
    with file_path.open("r", encoding = "utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError(f"Expected a Json in {file_path}")
    return data

def load_normalized_costs(sample_dir : Path = sample_dir) -> list[dict]:
    records : list[dict] = []
    for i in load_json(sample_dir / "aws_cur_sample.json"):
        records.append(normalize_aws_record(i))
    for i in load_json(sample_dir / "azure_cost_sample.json"):
        records.append(normalize_azure_record(i))
    for i in load_json(sample_dir / "gcp_billing_sample.json"):
        records.append(normalize_gcp_record(i))
    return records

def summarize_costs(records : list[dict]) -> dict:
    total_cost = 0.0
    by_provider : dict[str, float] = {}
    by_service : dict[str, float] = {}
    by_region : dict[str, float] = {}
    for rec in records:
        cost = rec["cost"]
        provider = rec["provider"]
        service = rec["service"]
        region = str(rec.get("region") or "global")
        total_cost += cost
        by_provider[provider] = round(by_provider.get(provider, 0.0) + cost, 2)
        by_service[service] = round(by_service.get(service, 0.0) + cost, 2)
        by_region[region] = round(by_region.get(region, 0.0) + cost, 2)
    sorted_service = dict(sorted(by_service.items(), key = lambda item : item[1], reverse = True))
    sorted_region = dict(sorted(by_region.items(), key = lambda item : item[1], reverse = True))
    return {
        "total_cost" : round(total_cost, 2),
        "by_provider" : by_provider,
        "by_service" : sorted_service,
        "by_region" : sorted_region,
        "record_count" : len(records)
    }

if __name__ == "__main__":
    all_records = load_normalized_costs()
    summary = summarize_costs(all_records)
    print("Summary : ", summary)