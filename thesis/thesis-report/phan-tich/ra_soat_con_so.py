"""Rà soát cuối, bước 3: tìm con số lệch giữa các chương.

Gom mọi số dạng Việt (0,768; 3.380.088; 17.112,6; 1,5) trong văn xuôi các chương và Tóm tắt, rồi
báo các cặp số khác chuỗi nhưng gần bằng nhau (lệch tương đối < 0,5%, hoặc chỉ khác chữ số cuối) mà
nằm ở hai chương khác nhau: đó là dấu hiệu cùng một đại lượng được viết khác nhau.
Chạy từ thư mục gốc eth-nl2sql/:  uv run python thesis/thesis-report/phan-tich/ra_soat_con_so.py
"""
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ["0_3_Abstract", "1_Introduction", "2_Literature_review", "3_Methodology",
         "4_Data_and_Benchmark", "5_Numerical_results", "6_Conclusions", "Appendix_C"]
NUM = re.compile(r"(?<![\w.,{])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+,\d+)(?![\w{])")


def value(s: str) -> float:
    return float(s.replace(".", "").replace(",", "."))


where = defaultdict(set)
for f in FILES:
    for line in (ROOT / "Chapter" / f"{f}.tex").read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("%"):
            continue
        line = re.sub(r"\\(label|ref|eqref|cite|includegraphics)\{[^}]*\}", "", line)
        for m in NUM.finditer(line):
            where[m.group(1)].add(f)
nums = sorted(where, key=value)
flags = []
for i, a in enumerate(nums):
    for b in nums[i + 1:]:
        va, vb = value(a), value(b)
        if vb == 0 or (vb - va) / vb > 0.005:
            break
        if va != vb and where[a] != where[b]:
            flags.append((a, sorted(where[a]), b, sorted(where[b])))
for a, wa, b, wb in flags:
    print(f"{a} {wa}  ~  {b} {wb}")
print("cặp nghi lệch:", len(flags), "| số khác nhau:", len(nums))
