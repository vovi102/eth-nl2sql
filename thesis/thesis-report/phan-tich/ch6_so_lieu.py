"""Số của Chương 6: số ví nạp tiền Bitget có nhãn trong bản chụp eth-labels (chỉ đọc).

Đếm trên data/raw/labels/eth-labels/accounts.csv của eth-nl2sql, chainId 1. Nhãn ví nạp tiền
có dạng "Bitget Dep: 0x..."; đếm theo tiền tố "Bitget Dep:" để không lẫn "Bitget: Deployer 1"
và "Bitget Wallet: Deployer" (cũng chứa chuỗi "Dep").
Chạy từ thư mục gốc eth-nl2sql/:  uv run python thesis/thesis-report/phan-tich/ch6_so_lieu.py
    -> ket-qua/ch6_so_lieu.json
"""
import csv
import sys

sys.dont_write_bytecode = True
from chung import DATA, dump  # noqa: E402

rows = [r for r in csv.DictReader(open(DATA / "raw" / "labels" / "eth-labels" / "accounts.csv", encoding="utf-8"))
        if r["chainId"] == "1"]
bitget = [r for r in rows if r["nameTag"].startswith("Bitget")]
dep_substr = [r for r in bitget if "Dep" in r["nameTag"]]
dep = [r for r in bitget if r["nameTag"].startswith("Bitget Dep:")]
R = {
    "bitget_prefix_rows": len(bitget),
    "bitget_contains_Dep_rows": len(dep_substr),
    "bitget_contains_Dep_not_deposit": sorted({r["nameTag"] for r in dep_substr} - {r["nameTag"] for r in dep}),
    "bitget_dep_rows": len(dep),
    "bitget_dep_addresses": len({r["address"].lower() for r in dep}),
}
dump("ch6_so_lieu.json", R)
print(R)
