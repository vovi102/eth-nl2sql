"""Số liệu của Phụ lục C (chỉ đọc eth-nl2sql): giờ GPU Kaggle, giá trị băm, phiên bản, thời gian chạy.

Chạy từ thư mục gốc eth-nl2sql/:
    uv run python thesis/thesis-report/phan-tich/phu_luc_c.py -> ket-qua/phu_luc_c.json
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from chung import DATA, PRED, REPO, dump, jload  # noqa: E402

R = {}
runs = {}
for p in sorted((REPO / "models" / "lora").glob("*/run.json")) + [REPO / "models" / "lora" / "3b-fp16" / "generate.json"]:
    d = jload(p)
    runs[str(p.relative_to(REPO))] = {"wall_seconds": d.get("wall_seconds"), "started": d.get("started"),
                                      "max_steps": (d.get("args") or {}).get("max_steps"),
                                      "versions": d.get("versions"), "python": (d.get("environment") or {}).get("python")}
R["kaggle_runs"] = runs
measured = sum(v["wall_seconds"] or 0 for v in runs.values())
R["kaggle_measured_seconds"] = measured
R["kaggle_measured_hours"] = round(measured / 3600, 2)
R["kaggle_docs_failed_runs_seconds"] = {"v1 torchao": 150, "v3 check_attention": 240}  # docs phase2-plan §8
R["kaggle_total_hours_with_docs"] = round((measured + 390) / 3600, 2)
R["git_head"] = subprocess.run(["git", "-C", str(REPO), "log", "-1", "--format=%H %ad", "--date=iso"],
                               capture_output=True, text=True).stdout.strip()
R["git_clean"] = subprocess.run(["git", "-C", str(REPO), "status", "--short"], capture_output=True,
                                text=True).stdout.strip() == ""


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


R["sha256"] = {str(p.relative_to(REPO)): sha(p) for p in [
    PRED / "phase1/dev/phase1-freeze.json", DATA / "train" / "freeze.json",
    REPO / "kaggle" / "phase2-train" / "config.json", DATA / "benchmark" / "manifest.json"]}
R["gguf_sha256_readme"] = dict(jload(PRED / "phase1/dev/phase1-freeze.json")["models"])
R["log_minutes"] = {}
for f in ("phase1/test/test-phase1.log", "phase2/test/test-phase2.log"):
    last = (PRED / f).read_text().splitlines()[-1]
    R["log_minutes"][Path(f).name] = last
R["bigquery_billed_bytes"] = sum(j.get("bytes_billed", 0) + j.get("parity_bytes_billed", 0)
                                 for j in (lambda js: js.values() if isinstance(js, dict) else js)(jload(DATA / "raw" / "2026-09" / "manifest.json")["jobs"]))
dump("phu_luc_c.json", R)
print(json.dumps({k: v for k, v in R.items() if k != "kaggle_runs"}, indent=1))
for k, v in runs.items():
    print(k, v["wall_seconds"], v["max_steps"], v["python"])
