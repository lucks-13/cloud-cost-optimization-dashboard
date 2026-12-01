import json
from pathlib import Path
from normalize import normalize_aws_record, normalize_azure_record, normalize_gcp_record

base_dir = Path(__file__).resolve().parent.parent
sample_dir = base_dir / "sample_data"

def load_json(file_path : Path) -> list[dict]:
    with file_path.open