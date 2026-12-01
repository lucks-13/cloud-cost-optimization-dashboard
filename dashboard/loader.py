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
        