"""Các số của Chương 2 tính lại từ file của eth-nl2sql (chỉ đọc).

Chạy từ thư mục gốc eth-nl2sql/:  uv run python thesis/thesis-report/phan-tich/ch2_so_lieu.py
    -> ket-qua/ch2_so_lieu.json
"""
import json
import re
import sys

sys.dont_write_bytecode = True
from chung import DATA, REPO, dump, jload  # noqa: E402

R = {}
# uint256: số chữ số thập phân lớn nhất
R["uint256_max_digits"] = len(str(2**256 - 1))
# Trọng số fp16 của mô hình 3B: (tổng tham số - tham số LoRA) x 2 byte
run = jload(REPO / "models" / "lora" / "3b-run" / "run.json")["parameters"]
base = run["total"] - run["trainable"]
R["3b_base_params"] = base
R["3b_fp16_bytes"] = base * 2
R["3b_fp16_GB"] = round(base * 2 / 1e9, 2)
# Kích thước file GGUF Q4_K_M ghi trong README
readme = (REPO / "README.md").read_text()
R["gguf_sizes_readme"] = re.findall(r"`(qwen2\.5-coder-[0-9.]+b-instruct-q4_k_m\.gguf)` \(([0-9,]+ GB)\)", readme)
R["gguf_file_bytes"] = {f.name: f.stat().st_size for f in sorted((REPO / "models").glob("*q4_k_m.gguf"))}
# Bit trung bình mỗi tham số của file Q4_K_M (tính cả siêu dữ liệu) và tỉ lệ so với fp16
for size, run_dir in (("3b", "3b-run"), ("1.5b", "1.5b-run")):
    prm = jload(REPO / "models" / "lora" / run_dir / "run.json")["parameters"]
    n = prm["total"] - prm["trainable"]
    gb = R["gguf_file_bytes"][f"qwen2.5-coder-{size}-instruct-q4_k_m.gguf"]
    R[f"{size}_base_params"] = n
    R[f"{size}_q4km_bits_per_param"] = round(gb * 8 / n, 2)
    R[f"{size}_fp16_over_q4km"] = round(n * 2 / gb, 2)
# Ba quan hệ được kiểm khi nạp và số dòng treo
rep = jload(DATA / "db" / "ethereum.report.json")
R["foreign_key_violations"] = rep.get("foreign_key_violations")
R["tables"] = sorted(rep["tables"])
# Cột của sáu bảng (Parquet), để đối chiếu Hình 2.1
import duckdb  # noqa: E402
import glob  # noqa: E402
con = duckdb.connect()
cols = {}
for t in ("blocks", "transactions", "token_transfers", "contracts", "tokens", "amended_tokens"):
    f = sorted(glob.glob(str(DATA / "raw" / "2026-09" / t / "*.parquet")))[0]
    cols[t] = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{f}')").fetchall()]
R["parquet_columns"] = cols
R["parquet_columns_total"] = sum(len(v) for v in cols.values())
dump("ch2_so_lieu.json", R)
print(json.dumps({k: v for k, v in R.items() if k != "parquet_columns"}, indent=1, ensure_ascii=False))
