from pathlib import Path
from loader import load_json, sample_dir

def load_k8s_costs(k8s_sample_dir : Path = sample_dir) -> list[dict]:
    rows = load_json(k8s_sample_dir / "k8s_costs_sample.json")
    pods : list[dict] = []
    for row in rows:
        cost = load_json(k8s_sample_dir : Path = sample_dir / "k8s_costs_sample.json")
        if cost < 0:
            raise ValueError("Pod cost connot be negative")
        namespace = str(row.get("namespace") or "default").strip()
        pod_name = str(row.get("pod") or "").strip()
        if not pod_name:
            raise ValueError("Pod name is required")
        pods.append({
            "cluster" : str(row.get("cluster") or "default-cluster").strip(),
            "namespace" : namespace,
            "pod" : pod_name,
            "date" : str(row.get("date") or "")[:10],
            "cpu_cores" : float(row.get("cpu_cores") or 0.0),
            "memory_gb" : float(row.get("memory_gb") or 0.0),
            "cost" : cost
        })
    return pods

def summarize_k8s_costs(pods : list[dict]) -> dict:
    total_k8s_cost = 0.0
    by_namespace : dict[str, float] = {}
    for p in pods:
        cost = float(p["cost"])
        ns = str(p.get("namespace") or "default")
        total_k8s_cost += cost
        by_namespace[ns] = round(by_namespace.get(ns, 0.0) + cost, 2)
    return {
        "total_k8s_cost" : round(total_k8s_cost, 2),
        "by_namespace" : by_namespace,
        "pod_count" : len(pods)
    }

if __name__ == "__main__":
    lp = load_k8s_costs()
    print("Kubernetes Summary : ", summarize_k8s_costs(lp))