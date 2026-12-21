"""Sinh Chapter/Appendix_A.tex (Phụ lục A: danh mục mẫu câu hỏi) từ code và dữ liệu của eth-nl2sql.

Chạy từ thư mục gốc eth-nl2sql/:
    PYTHONDONTWRITEBYTECODE=1 uv run python thesis/thesis-report/phan-tich/phu_luc_a.py
Nguồn (chỉ đọc):
- src/eth_nl2sql/benchmark/templates.py (TEMPLATES: nhóm, biến thể, khung SQL),
  src/eth_nl2sql/training/templates.py (TRAIN_TEMPLATES);
- data/benchmark/{dev,test}.jsonl (câu mẫu, nghĩa thuộc tính kể cả nghĩa ngầm), manifest.json
  (tập của mỗi mẫu);
- data/train/train.jsonl (câu mẫu của mẫu huấn luyện), data/train/manifest.json (leakage.near).
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from chung import DATA, REPO, dump, jlines, jload  # noqa: E402

sys.path.insert(0, str(REPO / "src"))
from eth_nl2sql.benchmark import templates as bt  # noqa: E402
from eth_nl2sql.training import templates as tt  # noqa: E402

OUT = HERE.parent / "Chapter" / "Appendix_A.tex"
GROUP_NAME = {
    "entity": "A. Thực thể có tập địa chỉ đóng", "address": "B. Ví hoặc contract có tên",
    "token": "C. Token", "class": "D. Tham chiếu theo lớp", "ambiguous": "E. Thuộc tính nhập nhằng",
    "plain": "F. Không có tên riêng hoặc có địa chỉ gõ sẵn", "nil": "G. Câu NIL",
    "unsupported": "H. Câu không hỗ trợ",
}
SPLIT_VI = {"dev": "phát triển", "test": "kiểm tra"}
SPLIT_AB = {"dev": "PT", "test": "KT"}
REL_VI = {"dimension": "theo ngày/giờ", "direction": "đổi chiều", "grain": "đổi mức thời gian",
          "mention": "đổi loại cụm đề cập"}


def printable(s: str) -> bool:
    """Chỉ chữ Latinh và tiếng Việt mà font T5 in được (bỏ câu có ký tự như ₮ của USD₮0)."""
    return all(ord(ch) < 0x250 or 0x1E00 <= ord(ch) <= 0x1EFF for ch in s)


def tex(s: str) -> str:
    rep = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
           "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    s = "".join(rep.get(ch, ch) for ch in s)
    s = re.sub(r'"([^"]*)"', r"``\1''", s)
    return re.sub(r"0x[0-9a-fA-F]{40}", lambda m: rf"\nolinkurl{{{m.group(0)}}}", s)


def frame(sql: str, slots: dict[str, str]) -> str:
    """Khung SQL: {target}/{token} giữ tên chỗ trống; các phần do bộ sinh điền thì ghi <...>."""
    s = sql
    s = s.replace("{time_and}", " AND <time>").replace("{time_where}", " WHERE <time>")
    s = s.replace("{block_time_where}", " WHERE <time on blocks>").replace("{scale}", "1e<decimals>")
    s = s.replace("{literal}", "'<0x address>'")
    return s


WIDTH = 74  # ký tự Courier \scriptsize (cỡ chữ gốc 13pt) vừa khung listing rộng 15 cm


def wrap_sql(s: str, width: int = WIDTH) -> list[str]:
    """Xuống dòng trước các từ khoá chính để listing dễ đọc (nội dung giữ nguyên)."""
    s = re.sub(r" (FROM|WHERE|GROUP BY|ORDER BY|LIMIT) ", r"\n\1 ", s)
    out = []
    for line in s.split("\n"):
        while len(line) > width:
            cut = line.rfind(" AND ", 0, width)
            cut = cut if cut > 20 else line.rfind(" ", 0, width)
            out.append(line[:cut])
            line = "  " + line[cut + 1:]
        out.append(line)
    return out


def wrap_comment(s: str, width: int = WIDTH) -> list[str]:
    """Dòng chú thích dài xuống dòng sau dấu phẩy, dòng tiếp vẫn bắt đầu bằng '--'."""
    out = []
    while len(s) > width:
        cut = s.rfind(", ", 0, width)
        out.append(s[:cut + 1])
        s = "--   " + s[cut + 2:]
    return out + [s]


bm = jload(DATA / "benchmark" / "manifest.json")
records = {s: jlines(DATA / "benchmark" / f"{s}.jsonl") for s in ("dev", "test")}
by_tpl: dict[str, list[dict]] = defaultdict(list)
for s, recs in records.items():
    for r in recs:
        by_tpl[r["template_id"]].append(r)


TEMPLATE = {t.template_id: t for t in bt.TEMPLATES}


def variant_of(r: dict) -> int:
    """Biến thể sinh ra câu: biến thể có loại chỗ trống trùng loại các cụm đề cập của câu."""
    t = TEMPLATE[r["template_id"]]
    if len(t.variants) == 1:
        return 0
    kinds = sorted(m["type"] for m in r["mentions"])
    hit = [i for i, v in enumerate(t.variants) if sorted(v.slots.values()) == kinds]
    assert len(hit) == 1, (r["question_id"], kinds)
    return hit[0]


def recs(tpl: str, vi: int) -> list[dict]:
    return [r for r in sorted(by_tpl[tpl], key=lambda r: r["question_id"]) if variant_of(r) == vi]


def example(tpl: str, vi: int, lang: str) -> str:
    rs = [r for r in recs(tpl, vi) if r["lang"] == lang and printable(r["question"])]
    return rs[0]["question"] if rs else ""


def senses(tpl: str, vi: int) -> str:
    """Nghĩa thuộc tính của một biến thể: x nói rõ ở mọi câu, +x ngầm ở mọi câu, (+)x lúc nói rõ
    lúc ngầm; nghĩa không hỗ trợ ghi sau 'unsupported:'."""
    mode: dict[str, set] = defaultdict(set)
    unsup: set[str] = set()
    for r in recs(tpl, vi):
        for p in r["properties"]:
            mode[p["sense_id"]].add(p["implicit"])
        unsup |= {u["sense_id"] for u in r["unsupported"]}
    out = [("+" if m == {True} else "(+)" if len(m) == 2 else "") + s for s, m in sorted(mode.items())]
    if unsup:
        out.append("unsupported: " + ", ".join(sorted(unsup)))
    return ", ".join(out)


def gname(g: str) -> str:
    """'A. Thực thể ...' -> 'A (thực thể ...)' cho caption."""
    letter, name = GROUP_NAME[g].split(". ", 1)
    return f"{letter} ({name[0].lower() + name[1:]})"


def tid(s: str) -> str:
    """Mã mẫu trong ô bảng: chỉ cho xuống dòng sau dấu gạch dưới."""
    return r"\texttt{" + tex(s).replace(r"\_", r"\_\allowbreak{}") + "}"


RAG = r">{\raggedright\arraybackslash}"


stats = {"benchmark_templates": len(bt.TEMPLATES), "train_templates": len(tt.TRAIN_TEMPLATES)}
parts: list[str] = []
P = parts.append

P(r"""\documentclass[../main.tex]{subfiles}
\begin{document}

% File này do thesis-report/phan-tich/phu_luc_a.py sinh ra từ code và dữ liệu của eth-nl2sql; không sửa tay.

Phụ lục này liệt kê đầy đủ các mẫu câu hỏi được nhắc ở mục~\ref{sec:benchmark-templates} và mục~\ref{sec:train-data}: 40 mẫu của bộ đánh giá và 30 mẫu chỉ dùng để huấn luyện. Danh mục được sinh tự động từ mã nguồn của danh mục mẫu và từ dữ liệu đã sinh, nên khớp với bộ đánh giá và dữ liệu huấn luyện mà Chương~\ref{chap:data} và Chương~\ref{chap:results} dùng.

\section{Mẫu câu hỏi của bộ đánh giá}
\label{sec:app-benchmark-templates}

Mỗi bảng dưới đây ứng với một nhóm A--H của Bảng~\ref{tab:benchmark-groups}, và ghi cho mỗi mẫu: mã mẫu, tập chứa mẫu, một câu tiếng Việt và một câu tiếng Anh lấy nguyên văn từ bộ đánh giá. Khung \gls{SQL} chuẩn của mỗi nhóm nằm trong một hình riêng, theo cùng thứ tự nhóm. Trong khung, \texttt{\{target\}} và \texttt{\{token\}} là các chỗ trống mang địa chỉ, được đánh thành ký hiệu giữ chỗ \texttt{\{E1\}}, \texttt{\{E2\}} theo thứ tự xuất hiện trong câu; bộ sinh điền \texttt{<time>} hay \texttt{<time on blocks>} là điều kiện thời gian trên bảng của câu truy vấn hay trên bảng \texttt{blocks} (không có khi câu hỏi không nói thời gian), \texttt{1e<decimals>} là hệ số chia của token, \texttt{'<0x address>'} là địa chỉ gõ sẵn trong câu hỏi. Dòng chú thích phía trên mỗi khung ghi nghĩa thuộc tính: không dấu là nói rõ ở mọi câu, \texttt{+} là ngầm ở mọi câu, \texttt{(+)} là lúc nói rõ lúc ngầm, \texttt{unsupported:} là nghĩa không hỗ trợ. Bốn mẫu nhóm E có hai biến thể, cho đích là thực thể hay địa chỉ và cho đích là token, mỗi biến thể có dòng và khung riêng.
""")

for g in bt.GROUPS:
    tpls = [t for t in bt.TEMPLATES if t.group == g]
    label = f"tab:app-{g}"
    P(r"""
\begin{table}[!htbp]
\centering
\footnotesize
\setlength{\tabcolsep}{3pt}
\begin{tabular}{|""" + RAG + "p{4.1cm}|" + RAG + "p{1.2cm}|" + RAG + "p{4.3cm}|" + RAG + r"""p{4.3cm}|}
\hline
\textbf{Mẫu} & \textbf{Tập} & \textbf{Câu tiếng Việt} & \textbf{Câu tiếng Anh} \\
\hline\hline""")
    for t in tpls:
        split = bm["templates"][t.template_id]["split"]
        for i in range(len(t.variants)):
            tag = rf" (biến thể {i + 1})" if len(t.variants) > 1 else ""
            P(rf"{tid(t.template_id)}{tag} & {SPLIT_VI[split]} & {tex(example(t.template_id, i, 'vi'))} & {tex(example(t.template_id, i, 'en'))} \\")
            P(r"\hline")
    P(rf"""\end{{tabular}}
\caption{{Mẫu câu hỏi nhóm {gname(g)}}}
\label{{{label}}}
\end{{table}}""")
    lines = []
    for t in tpls:
        for i, v in enumerate(t.variants):
            tag = f" (variant {i + 1})" if len(t.variants) > 1 else ""
            lines += wrap_comment(f"-- {t.template_id}{tag}: {senses(t.template_id, i)}")
            if v.sql:
                lines += wrap_sql(frame(v.sql, v.slots))
            else:
                lines.append("-- no SQL: the expected answer is " + ("NIL" if g == "nil" else "unsupported"))
        lines.append("")
    body = "\n".join(lines).rstrip()
    assert all(ord(ch) < 128 for ch in body), "listing phải chỉ có ASCII"
    assert all(len(x) <= WIDTH for x in body.split("\n")), "dòng listing dài hơn WIDTH"
    has_sql = any(v.sql for t in tpls for v in t.variants)
    cap = (f"Khung SQL chuẩn và nghĩa thuộc tính của các mẫu nhóm {gname(g)}" if has_sql
           else f"Nghĩa thuộc tính và đáp án đúng của các mẫu nhóm {gname(g)}")
    P(rf"""
\begin{{figure}}[!htbp]
\centering
\begin{{lstlisting}}[basicstyle=\scriptsize\ttfamily, columns=fullflexible, frame=single, keepspaces=true, breaklines=true, upquote=true, postbreak=\mbox{{\textcolor{{gray}}{{$\hookrightarrow$}}\space}}]
{body}
\end{{lstlisting}}
\caption{{{cap}}}
\label{{fig:app-sql-{g}}}
\end{{figure}}""")

# Liệt kê để mọi bảng và hình được tham chiếu
refs = ", ".join(rf"\ref{{tab:app-{g}}}" for g in bt.GROUPS)
figs = ", ".join(rf"\ref{{fig:app-sql-{g}}}" for g in bt.GROUPS)
P(rf"""
Các Bảng {refs} liệt kê 40 mẫu theo nhóm, và các Hình {figs} cho khung \gls{{SQL}} tương ứng. Nhóm G và H không có khung \gls{{SQL}}, vì đáp án đúng là quyết định \gls{{NIL}} hoặc không hỗ trợ.

Không khung nào lọc theo tên hay symbol hay cần phép nối, vì bộ liên kết đã đổi mọi tên riêng thành tập địa chỉ. Nhóm A, B và D chủ yếu lọc \texttt{{transactions}} theo \texttt{{\{{target\}}}} và chỉ khác ở loại đích; nhóm C lọc \nolinkurl{{token_transfers}} theo \texttt{{\{{token\}}}}; ở nhóm E, biến thể 1 truy vấn \texttt{{transactions}} còn biến thể 2 truy vấn \nolinkurl{{token_transfers}}, nên cùng chữ ``khối lượng'' cho hai câu \gls{{SQL}} khác nhau tuỳ loại đích (mục~\ref{{sec:benchmark-templates}}).
""")

# ---- 30 mẫu huấn luyện ----
near = jload(DATA / "train" / "manifest.json")["leakage"]["near"]
train_recs = jlines(DATA / "train" / "train.jsonl")
train_ex = {}
for r in sorted(train_recs, key=lambda r: r["question_id"]):
    if r["lang"] == "vi" and printable(r["question"]):
        train_ex.setdefault(r["template_id"], r["question"])
rel_count = defaultdict(int)
near_templates = 0
P(r"""
\clearpage
\section{Mẫu câu hỏi chỉ dùng để huấn luyện}
\label{sec:app-train-templates}

@@TRAIN_TABLES@@ liệt kê 30 mẫu chỉ dùng để huấn luyện theo nhóm, mỗi mẫu kèm một câu tiếng Việt lấy từ dữ liệu huấn luyện và các mẫu của bộ đánh giá gần nó theo định nghĩa ở mục~\ref{sec:train-templates}, cùng tập (PT: tập phát triển, KT: tập kiểm tra) và loại quan hệ gần. Mẫu không có quan hệ gần nào để trống cột cuối.
""")
groups_order = list(bt.GROUPS[:6])
train_sorted = sorted(tt.TRAIN_TEMPLATES, key=lambda t: groups_order.index(t.group))


def row_lines(t) -> int:
    """Ước lượng số dòng \\scriptsize của một hàng: câu ví dụ ~30 ký tự/dòng; mỗi mẫu gần
    ~27 ký tự Courier/dòng, kể cả phần (tập, quan hệ)."""
    sent = len(train_ex.get(t.template_id, ""))
    rel = sum(-(-(len(r.split(":")[1]) + 16) // 27) for r in near.get(t.template_id, []))
    return max(2, -(-sent // 30), rel) + 1


chunks, cur, used = [], [], 0
BUDGET = 100  # số dòng \\scriptsize của một bảng vừa một trang, kể cả caption
for t in train_sorted:
    n = row_lines(t)
    if cur and used + n > BUDGET:
        chunks.append(cur)
        cur, used = [], 0
    cur.append(t)
    used += n
chunks.append(cur)
stats["train_tables"] = len(chunks)
for hi, chunk in enumerate(chunks, 1):
    P(r"""
\begin{table}[!htbp]
\centering
\scriptsize
\setlength{\tabcolsep}{3pt}
\begin{tabular}{|""" + RAG + "p{3.9cm}|" + RAG + "p{0.8cm}|" + RAG + "p{4.3cm}|" + RAG + r"""p{5.0cm}|}
\hline
\textbf{Mẫu huấn luyện} & \textbf{Nhóm} & \textbf{Câu tiếng Việt} & \textbf{Mẫu gần trong bộ đánh giá} \\
\hline\hline""")
    for t in chunk:
        rels = near.get(t.template_id, [])
        if rels:
            near_templates += 1
        cells = []
        for rel in rels:
            sp, tpl, kind = rel.split(":")
            rel_count[kind] += 1
            cells.append(rf"{tid(tpl)} ({SPLIT_AB[sp]}, {REL_VI[kind]})")
        letter = GROUP_NAME[t.group][0]
        P(rf"{tid(t.template_id)} & {letter} & {tex(train_ex.get(t.template_id, ''))} & {'; '.join(cells)} \\")
        P(r"\hline")
    P(rf"""\end{{tabular}}
\caption{{Mẫu câu hỏi chỉ dùng để huấn luyện ({hi}/{len(chunks)})}}
\label{{tab:app-train-{hi}}}
\end{{table}}""")
P(r"""
\end{document}
""")
n_tab = stats["train_tables"]
train_refs = (", ".join(rf"Bảng~\ref{{tab:app-train-{i}}}" for i in range(1, n_tab))
              + rf" và Bảng~\ref{{tab:app-train-{n_tab}}}")
OUT.write_text("\n".join(parts).replace("@@TRAIN_TABLES@@", train_refs))
stats["near_pairs_by_kind"] = dict(rel_count)
stats["train_templates_with_near"] = near_templates
dump("phu_luc_a.json", stats)
print(stats, "->", OUT)
