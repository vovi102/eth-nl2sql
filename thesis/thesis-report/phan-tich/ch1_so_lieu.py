"""Ví dụ dẫn dắt của Chương 1: Tornado Cash nhận bao nhiêu ETH trong tuần đầu tháng 9/2026.

Đọc Parquet bằng DuckDB trong bộ nhớ, TimeZone='UTC'; tập địa chỉ lấy từ file CSV của KB
(entity_addresses.csv, thực thể tornado-cash).
Chạy từ thư mục gốc eth-nl2sql/:  uv run python thesis/thesis-report/phan-tich/ch1_so_lieu.py
"""
import csv
import sys

sys.dont_write_bytecode = True
import duckdb  # noqa: E402
from chung import DATA, dump  # noqa: E402

rows = list(csv.DictReader(open(DATA / "entity_knowledge_base" / "entity_addresses.csv")))
addrs = sorted({r["address"].lower() for r in rows if r.get("entity_id") == "tornado-cash"})
con = duckdb.connect(config={"TimeZone": "UTC"})
con.execute("SET TimeZone='UTC'")
files = [str(DATA / "raw" / "2026-09" / "transactions" / f"transactions_2026-09-0{d}.parquet") for d in range(1, 9)]
q = f"""SELECT SUM(CAST(value AS DECIMAL(38,0)))/1e18, COUNT(*) FROM read_parquet({files})
WHERE lower(to_address) IN ({','.join("'" + a + "'" for a in addrs)}) AND receipt_status = 1
AND block_timestamp >= TIMESTAMP '2026-09-01 00:00:00' AND block_timestamp < TIMESTAMP '2026-09-08 00:00:00'"""
eth, n = con.execute(q).fetchone()
R = {"addresses": len(addrs), "eth_received": float(eth), "successful_tx": n,
     "timezone": con.execute("SELECT current_setting('TimeZone')").fetchone()[0],
     "contract_flag": sum(1 for r in rows if r.get("entity_id") == "tornado-cash" and r.get("is_contract") == "true")}
dump("ch1_so_lieu.json", R)
print(R)
