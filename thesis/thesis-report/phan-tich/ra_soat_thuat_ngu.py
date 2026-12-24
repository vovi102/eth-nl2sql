"""Rà soát cuối, bước 1: tiếng Anh trong ngoặc chỉ đặt ở lần xuất hiện đầu tiên của thuật ngữ.

Chạy từ thư mục gốc eth-nl2sql/, với P=thesis/thesis-report/phan-tich:
       uv run python $P/ra_soat_thuat_ngu.py           (báo cáo)
       uv run python $P/ra_soat_thuat_ngu.py --apply   (sửa Chapter/*.tex)
       uv run python $P/ra_soat_thuat_ngu.py --check   (thoát 1 nếu còn lỗi)
Thứ tự đọc: Chương 1 -> 6 -> Phụ lục A -> C; bỏ Tóm tắt (quy định riêng), dòng comment, listing,
tiêu đề mục, caption và ô bảng (dòng có &). Với mỗi cặp (tiếng Việt, tiếng Anh) của comment đầu
glossary.tex và các thuật ngữ cùng loại mà các chương đã dùng, lần xuất hiện đầu tiên của cụm tiếng
Việt trong văn xuôi phải mang " (tiếng Anh)", và không chỗ nào khác mang nó.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ["1_Introduction", "2_Literature_review", "3_Methodology", "4_Data_and_Benchmark",
         "5_Numerical_results", "6_Conclusions", "Appendix_A", "Appendix_B", "Appendix_C"]
# (cụm tiếng Việt như trong văn bản, tiếng Anh trong ngoặc)
PAIRS = [
    ("liên kết thực thể", "entity linking"), ("liên kết lược đồ", "schema linking"),
    ("liên kết giá trị", "value linking"), ("ký hiệu giữ chỗ", "placeholder"),
    ("khối gợi ý", "evidence"), ("cụm đề cập", "mention"), ("bí danh", "alias"),
    ("mẫu câu hỏi", "template"), ("bộ đánh giá", "benchmark"),
    ("nghĩa thuộc tính", "property sense"), ("tinh chỉnh", "fine-tune"),
    ("tập phát triển", "dev"), ("tập kiểm tra", "test"), (r"\gls{SQL} chuẩn", "gold SQL"),
    ("liên kết chuẩn", "oracle linking"), ("mẫu gần", "near template"), ("mẫu xa", "far template"),
    ("thực thể giữ riêng", "held-out entities"), ("điểm lưu", "checkpoint"),
    ("bộ điều hợp", "adapter"), ("lượng tử hoá", "quantization"), ("lược đồ", "schema"),
    ("ứng viên", "candidate"), ("điểm ưu tiên", "prior"), ("thí nghiệm bỏ thành phần", "ablation"),
]
SKIP_LINE = re.compile(r"^\s*(%|\\section|\\subsection|\\caption|\\label|\\begin|\\end|\\hline)|&")


def chapters():
    for f in FILES:
        p = ROOT / "Chapter" / f"{f}.tex"
        yield f, p, p.read_text(encoding="utf-8")


def prose_lines(text):
    """(số dòng, nội dung) của các dòng văn xuôi, bỏ listing."""
    in_lst = False
    for i, line in enumerate(text.splitlines()):
        if "\\begin{lstlisting}" in line:
            in_lst = True
        if in_lst:
            if "\\end{lstlisting}" in line:
                in_lst = False
            continue
        if SKIP_LINE.search(line):
            continue
        yield i, line


def pattern(vi, en):
    # cụm tiếng Việt (không phân biệt hoa thường ở chữ đầu), có thể kèm " (en...)" ngay sau
    first = re.escape(vi[0])
    head = f"[{vi[0].upper()}{vi[0].lower()}]" if vi[0].isalpha() else first
    vi_re = head + re.escape(vi[1:])
    guard = {"liên kết chuẩn": "(?<!nhãn )", "lược đồ": "(?<!liên kết )"}.get(vi, "")
    return re.compile(rf"{guard}(?<![\wÀ-ỹ]){vi_re}(?![\wÀ-ỹ])( \({re.escape(en)}\))?")


def scan():
    rows = {}
    for vi, en in PAIRS:
        pat = pattern(vi, en)
        occ = []
        for f, p, text in chapters():
            for i, line in prose_lines(text):
                for m in pat.finditer(line):
                    occ.append((f, i, m.start(), m.group(1) is not None))
        rows[(vi, en)] = occ
    return rows


def report(rows):
    bad = 0
    for (vi, en), occ in rows.items():
        if not occ:
            continue
        withen = [o for o in occ if o[3]]
        ok = len(withen) == 1 and withen[0] == occ[0] or (not withen and False)
        status = "OK" if ok else "SỬA"
        bad += not ok
        print(f"[{status}] {vi} ({en}): lần đầu {occ[0][0]}:{occ[0][1] + 1}; có tiếng Anh ở "
              + ", ".join(f"{o[0]}:{o[1] + 1}" for o in withen))
    print("thuật ngữ cần sửa:", bad)
    return bad


def apply(rows):
    edits = {}  # file -> list of (line, col, action, vi, en)
    for (vi, en), occ in rows.items():
        if not occ:
            continue
        first = occ[0]
        for o in occ:
            if o is first and not o[3]:
                edits.setdefault(o[0], []).append((o[1], o[2], "add", vi, en))
            elif o is not first and o[3]:
                edits.setdefault(o[0], []).append((o[1], o[2], "drop", vi, en))
    for f, p, text in chapters():
        if f not in edits:
            continue
        lines = text.splitlines(keepends=True)
        for ln, col, action, vi, en in sorted(edits[f], key=lambda e: (e[0], -e[1])):
            line = lines[ln]
            m = pattern(vi, en).match(line, col)
            if action == "add":
                lines[ln] = line[:m.end()] + f" ({en})" + line[m.end():]
            else:
                lines[ln] = line[:m.start(1)] + line[m.end(1):]
            print(f"{action} {f}:{ln + 1} {vi} ({en})")
        p.write_text("".join(lines), encoding="utf-8")


rows = scan()
if "--apply" in sys.argv:
    apply(rows)
    rows = scan()
bad = report(rows)
if "--check" in sys.argv and bad:
    sys.exit(1)
