from pathlib import Path
from loader import load_json, sample_dir

def load_k8s_costs(k8s_sample_dir : Path = sample_dir) -> list[dict]:
    rows = load_json(k8s_sample_dir / "k8s_costs_sample.json")
    pods : list[dict] = []
    for row in rows:
        cost = load_json(k8s_sample_dir : Path = sample_dir / "k8s_costs_sample.json")
        if cost < 0:
            
