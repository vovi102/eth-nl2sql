"""Sinh Chapter/Appendix_B.tex (Phụ lục B: prompt đầy đủ và bản ghi liên kết của câu q00014).

Chạy từ thư mục gốc eth-nl2sql/:
    PYTHONDONTWRITEBYTECODE=1 uv run python thesis/thesis-report/phan-tich/phu_luc_b.py
Nguồn (chỉ đọc): data/prompts/dev.predictions.prompts.jsonl, data/predictions/phase1/dev/
dev.predictions.prompts.qwen2.5-coder-3b-instruct-q4_k_m.{jsonl,ex-details.jsonl},
data/linking/dev.predictions.jsonl, data/benchmark/dev.jsonl. Địa chỉ thay cho {E1} lấy bằng
EntityLinker.placeholder_addresses (như B8); kết quả truy vấn chạy trên DuckDB chỉ đọc, TimeZone UTC.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from chung import DATA, PRED, REPO, dump, jlines  # noqa: E402

sys.path.insert(0, str(REPO / "src"))
from eth_nl2sql.linking.linker import EntityLinker, substitute_placeholders  # noqa: E402
from eth_nl2sql.linking.resources import load_resources  # noqa: E402
from eth_nl2sql.sql.execution import SqlRunner  # noqa: E402

Q = "q00014"
RUN = "phase1/dev/dev.predictions.prompts.qwen2.5-coder-3b-instruct-q4_k_m"
OUT = HERE.parent / "Chapter" / "Appendix_B.tex"


def row(path: Path) -> dict:
    return next(r for r in jlines(path) if r["question_id"] == Q)


prompt = row(DATA / "prompts" / "dev.predictions.prompts.jsonl")
pred = row(PRED / f"{RUN}.jsonl")
detail = row(PRED / f"{RUN}.ex-details.jsonl")
link = row(DATA / "linking" / "dev.predictions.jsonl")
gold = row(DATA / "benchmark" / "dev.jsonl")
assert detail["correct"] and len(pred["attempts"]) == 1

db = DATA / "db" / "ethereum.duckdb"
linker = EntityLinker(load_resources(db, DATA / "entity_knowledge_base"))
addr = linker.placeholder_addresses(link)
full_sql = substitute_placeholders(pred["sql"], addr)
with SqlRunner(db) as runner:
    tz = runner.con.execute("SELECT current_setting('TimeZone')").fetchone()[0]
    assert tz == "UTC"
    got = runner.run(pred["sql"], addr)
    ref = runner.run(gold["gold_sql"], linker.placeholder_addresses(gold))
assert got.ok and ref.ok

n = len(addr["E1"])
shown = addr["E1"][:3]
short_list = "(" + ", ".join(f"'{a}'" for a in shown) + f", ... /* {n - 3} more, {n} in all */)"
short_sql = full_sql.split("IN (")[0] + "IN " + short_list

system = prompt["messages"][0]["content"]
user = prompt["messages"][1]["content"]
reply = pred["attempts"][0]["reply"]
for s in (system, user, reply, short_sql):
    assert all(ord(ch) < 128 for ch in s), "listing phải chỉ có ASCII"


def js(obj) -> str:
    return json.dumps(obj, ensure_ascii=True, indent=1)


link_view = {k: link[k] for k in ("mentions", "properties", "time", "unsupported", "warnings")}
gold_view = {k: gold[k] for k in ("mentions", "properties", "time", "unsupported", "warnings")}
stats = {"addresses_E1": n, "result_pred": [list(map(str, r)) for r in got.rows],
         "result_gold": [list(map(str, r)) for r in ref.rows], "columns_pred": got.columns,
         "prompt_tokens": pred["attempts"][0]["prompt_tokens"],
         "cached_tokens": pred["attempts"][0]["cached_tokens"],
         "completion_tokens": pred["attempts"][0]["completion_tokens"],
         "user_chars": len(user), "system_chars": len(system)}
value = f"{int(got.rows[0][0]):,}".replace(",", ".")
ptok = f"{stats['prompt_tokens']:,}".replace(",", ".")
ctok = f"{stats['cached_tokens']:,}".replace(",", ".")

LST = (r"[basicstyle=\scriptsize\ttfamily, columns=fullflexible, frame=single, keepspaces=true, breaklines=true,"
       r" upquote=true, postbreak=\mbox{\textcolor{gray}{$\hookrightarrow$}\space}]")
tex = rf"""\documentclass[../main.tex]{{subfiles}}
\begin{{document}}

% File này do thesis-report/phan-tich/phu_luc_b.py sinh ra từ dữ liệu của eth-nl2sql; không sửa tay.

Phụ lục này minh hoạ đầy đủ định dạng ở mục~\ref{{sec:linking}} và mục~\ref{{sec:prompt}} bằng câu q00014 của tập phát triển, ``{gold['question']}'', là câu ví dụ chạy xuyên suốt Chương~\ref{{chap:method}}. Mục~\ref{{sec:app-prompt-full}} cho prompt đầy đủ mà Hình~\ref{{fig:evidence}} đã lược bớt, cùng câu trả lời của mô hình; mục~\ref{{sec:app-linking-record}} cho bản ghi liên kết đặt cạnh nhãn chuẩn. Hai tin nhắn của prompt và câu trả lời của mô hình được chép nguyên văn từ file dữ liệu của dự án; bản ghi liên kết và nhãn chuẩn chỉ giữ các trường liên quan và được in lại dưới dạng JSON thụt lề, còn danh sách địa chỉ được lược bớt như ghi trong hình. Dấu $\hookrightarrow$ đánh dấu chỗ một dòng dài được ngắt để vừa khổ giấy.

\section{{Một prompt đầy đủ}}
\label{{sec:app-prompt-full}}

Hình~\ref{{fig:app-prompt-system}} và Hình~\ref{{fig:app-prompt-user}} là hai tin nhắn của prompt mặc định: tin nhắn hệ thống với sáu quy tắc, và tin nhắn người dùng gồm lược đồ của sáu bảng, khối gợi ý và câu hỏi. Theo bộ tách từ của mô hình, cả prompt dài {ptok} token kể cả khuôn chat, trong đó {ctok} token đầu được \texttt{{llama-server}} lấy lại từ bộ nhớ đệm, đúng bằng phần chung của các prompt tập phát triển (mục~\ref{{sec:prompt-structure}}).

\begin{{figure}}[!htbp]
\centering
\begin{{lstlisting}}{LST}
{system}
\end{{lstlisting}}
\caption{{Tin nhắn hệ thống của prompt mặc định}}
\label{{fig:app-prompt-system}}
\end{{figure}}

\begin{{lstlisting}}{LST}
{user}
\end{{lstlisting}}
\captionof{{figure}}{{Tin nhắn người dùng của prompt cho câu q00014: lược đồ, khối gợi ý và câu hỏi}}
\label{{fig:app-prompt-user}}
\medskip

Mô hình 3B ở cấu hình mặc định của giai đoạn 1 trả lời đúng ngay ở lần thử đầu, sau {stats['completion_tokens']} token; câu trả lời ở Hình~\ref{{fig:app-reply}}. Bước B8 lấy câu \gls{{SQL}} trong khối mã, rồi thay \texttt{{\{{E1\}}}} bằng danh sách {n} địa chỉ của Tornado.Cash, lấy từ chính bản ghi liên kết đã dựng prompt; Hình~\ref{{fig:app-reply}} chỉ in ba địa chỉ đầu. Câu truy vấn sau khi thay trả về {value} người dùng, cùng kết quả với \gls{{SQL}} chuẩn, nên câu được chấm đúng.

\begin{{figure}}[!htbp]
\centering
\begin{{lstlisting}}{LST}
-- Reply of the model (attempt 1)
{reply}

-- After B8 replaces {{E1}} (list shortened here)
{short_sql}
\end{{lstlisting}}
\caption{{Câu trả lời của mô hình 3B cho câu q00014 và câu truy vấn sau khi thay ký hiệu giữ chỗ}}
\label{{fig:app-reply}}
\end{{figure}}

\section{{Một bản ghi liên kết}}
\label{{sec:app-linking-record}}

Hình~\ref{{fig:app-linking}} đặt bản ghi do bộ liên kết sinh cho câu q00014 cạnh nhãn chuẩn của câu này trong bộ đánh giá. Hai bản ghi có cùng cụm đề cập ``the mixer'' với đích \texttt{{tornado-cash}} và ký hiệu \texttt{{E1}}, cùng hai nghĩa thuộc tính và cùng khoảng thời gian; bản ghi của bộ liên kết có thêm danh sách ứng viên, ở đây chỉ một ứng viên với điểm 1,6 như mục~\ref{{sec:resolve}} đã tính. Chỗ khác duy nhất là phạm vi của nghĩa \nolinkurl{{distinct_senders}}: bộ liên kết lấy cả cụm ``How many users'', vì cụm của nghĩa loại phép đếm được chấp nhận kèm lượng từ (mục~\ref{{sec:property}}), còn nhãn chuẩn chỉ đánh dấu ``users''. Phép đo nghĩa thuộc tính ở mục~\ref{{sec:metrics}} so tập nghĩa chứ không so vị trí, nên khác biệt này không bị tính là lỗi.

\begin{{figure}}[!htbp]
\centering
\begin{{minipage}}[t]{{0.49\linewidth}}
\begin{{lstlisting}}{LST}
-- Linker output
{js(link_view)}
\end{{lstlisting}}
\end{{minipage}}\hfill
\begin{{minipage}}[t]{{0.49\linewidth}}
\begin{{lstlisting}}{LST}
-- Gold label
{js(gold_view)}
\end{{lstlisting}}
\end{{minipage}}
\caption{{Bản ghi liên kết của câu q00014: đầu ra của bộ liên kết và nhãn chuẩn}}
\label{{fig:app-linking}}
\end{{figure}}

\end{{document}}
"""
OUT.write_text(tex)
dump("phu_luc_b.json", stats)
print(stats)
