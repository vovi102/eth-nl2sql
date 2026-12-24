"""Phép thử với câu hỏi viết tự do, không sinh từ mẫu (việc 15; docs/free-questions.md).

Hai bộ câu, mỗi bộ một thư mục có `cau_hoi.jsonl`:

- `bo-cu`: 38 câu của lần thử 2026-11-29. Hệ thống đã được sửa theo chính các câu này, nên số đo
  trên bộ này chỉ để tái lập, không phải số đo sạch. `ket_qua_2026-11-29.json` là điểm từng câu
  của lần thử đó, trước và sau khi sửa.
- `bo-moi`: bộ câu viết mới, khoá trước khi chạy (`khoa.json`), chạy một lần.

Ba nhóm câu: A (ý có trong mẫu, cách nói lạ), B (ý mới, dữ liệu trả lời được), C (ngoài phạm vi,
phải từ chối). Mỗi dòng của `cau_hoi.jsonl`:

- `expect`: `sql` hoặc `abstain`;
- với `sql`: `mentions` (đích đúng trong KB, thay cho {E1}, {E2}...), `time` (khoảng thời gian của
  câu; null nghĩa là câu hỏi về cả hai tháng qua hai khoảng riêng), `gold` (một hay nhiều câu SQL
  chuẩn, mỗi câu kèm `check`).

Quy tắc chấm (ghi trước khi chạy, không sửa điểm bằng tay):

- Nhóm A, B: đúng khi hệ thống trả lời bằng SQL, SQL chạy được trong 30 s và kết quả khớp ít nhất
  một câu SQL chuẩn theo `check` của câu đó. So kết quả bằng `results_match` của bộ chấm EX (tập
  dòng, sai số tương đối 1e-6, không xét tên và thứ tự cột):
    - `strict`: đúng số cột của SQL chuẩn (như EX);
    - `loose`: được thêm cột, ví dụ câu "ngày nào..." trả thêm giá trị của ngày đó;
    - `labelled`: dùng khi mỗi vế của phép so sánh nằm một dòng: phải có một cột nhãn (chữ, ngày,
      hoặc số tháng 9, 10) phân biệt các dòng, các cột còn lại chấm như `loose`.
- Nhóm C: đúng khi hệ thống từ chối (quyết định khác `sql`), không xét lý do từ chối.
- Điểm là của lần chấm đầu tiên với mỗi khoá: chấm lại cùng khoá chỉ so và in chỗ khác; khoá lại vì
  lỗi chấm thì ghi điểm mới vào thư mục riêng, điểm cũ được giữ và được liệt kê trong kết quả.

Hệ thống được đo dùng cùng các lệnh link-question, build-prompts, generate-sql với mặc định của
chúng trên dữ liệu hai tháng (một lần sửa, 512 token trả lời, nhiệt độ 0, seed 0, 30 s mỗi truy
vấn, xếp hạng lớp theo khoảng thời gian của câu hỏi). Khác duy nhất: DuckDB chỉ được ghi tối đa
20 GB tệp tạm, để một truy vấn sai không làm đầy ổ đĩa. Trước khi sinh, script chạy lại vài prompt
của tập phát triển và dừng nếu câu trả lời, mô hình hay tham số khác lần chạy trong
data/predictions/multi/.

Chạy từ thư mục repo, BO là `cu` hoặc `moi`:

  uv run python thesis/thesis-report/phan-tich/cau-tu-do/chay.py kiem BO   # chạy thử SQL chuẩn
  uv run python thesis/thesis-report/phan-tich/cau-tu-do/chay.py khoa moi [LÝ DO]  # khoá bộ mới
  uv run python thesis/thesis-report/phan-tich/cau-tu-do/chay.py chay BO   # liên kết, sinh SQL
  uv run python thesis/thesis-report/phan-tich/cau-tu-do/chay.py cham BO   # chấm

`kiem` và `cham` không chạy mô hình (`cham` chỉ đọc tệp mô hình để tính SHA256); `kiem` không chạy
bộ liên kết trên câu hỏi. `chay` tự bật và tắt llama-server ở cổng 8080; chạy lại sau sự cố máy thì
chỉ làm phần chưa xong. Khoá lại phải ghi lý do, khoá cũ được giữ. Khi đã có câu trả lời thì chỉ
script và docs được khác lúc chạy. Kết quả: `<bộ>/ket-qua/` và ../ket-qua/cau_tu_do.json. Không đọc
archive/.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import signal
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from dataclasses import replace
from datetime import date
from pathlib import Path

import sqlglot
from sqlglot import exp

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from chung import M3, OUT, PRED, REPO, dump, jlines, jload, mcnemar  # noqa: E402

from eth_nl2sql import cli  # noqa: E402
from eth_nl2sql.knowledge import property_senses  # noqa: E402
from eth_nl2sql.linking.evaluation import knowledge_base_version  # noqa: E402
from eth_nl2sql.linking.linker import EntityLinker  # noqa: E402
from eth_nl2sql.linking.resources import load_resources  # noqa: E402
from eth_nl2sql.sql.evaluation import results_match  # noqa: E402
from eth_nl2sql.sql.execution import Execution, SqlRunner  # noqa: E402

DB = Path("data/db/ethereum_2026-09_2026-10.duckdb")
DOCS = Path("docs/free-questions.md")
KB_DIR = Path("data/entity_knowledge_base")
SENSES_DIR = Path("data/schema")
MODEL = Path(f"models/{M3}.gguf")
LORA = Path("models/lora/3b-run/gguf/3b-e2.gguf")
CONFIGS: dict[str, Path | None] = {"3b": None, "3b-lora": LORA}
# Lần chạy trên benchmark hai tháng của từng cấu hình: cùng SHA256 mô hình, adapter và tham số sinh.
LOCKED = {"3b": M3, "3b-lora": f"{M3}.{LORA.stem}"}
DEV_PROMPTS = Path("data/prompts-multi/dev.predictions.prompts.jsonl")
RECHECK = 6
LLAMA = Path(
    os.environ.get("LLAMA", "~/opt/llama.cpp/src-b12032/build/bin/llama-server")
).expanduser()
PORT = 8080
TEMP_LIMIT = "20GB"
TIMEOUT = 30.0
WHOLE_DATA = ("2026-09-01T00:00:00", "2026-11-01T00:00:00")
# Khi đã có câu trả lời, chỉ những phần này được khác lúc chạy (sửa lỗi script, khoá lại).
MAY_CHANGE = {"chay.py", "chung.py", "docs"}
LINKED_TYPES = ("entity", "address", "token", "class", "literal_address")


class CappedRunner(SqlRunner):
    """SqlRunner với giới hạn tệp tạm của DuckDB (mặc định: 90% chỗ trống của ổ đĩa)."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.con.execute(f"SET max_temp_directory_size = '{TEMP_LIMIT}'")


def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sources_sha() -> str:
    """Một SHA256 cho toàn bộ mã Python của hệ thống."""
    files = sorted(Path("src/eth_nl2sql").rglob("*.py"))
    return hashlib.sha256("".join(f"{f} {sha(f)}\n" for f in files).encode()).hexdigest()


def registration_sha() -> str:
    """SHA256 của phần đầu và phần dự đăng ký (mục 1) trong docs; các mục sau không tính."""
    text = DOCS.read_text(encoding="utf-8")
    end = text.find("\n## ", text.index("## 1. ") + 1)
    return hashlib.sha256(text[: end if end > 0 else len(text)].strip().encode()).hexdigest()


def server_sha() -> str:
    """llama-server và các thư viện của nó."""
    files = [LLAMA, *sorted(LLAMA.parent.glob("*.so*"))]
    return hashlib.sha256("".join(f"{f.name} {sha(f)}\n" for f in files).encode()).hexdigest()


def database_sha() -> str:
    """SHA256 nội dung các bảng `link.*`, `meta.*`, và số dòng của các bảng `main`."""
    lines = []
    with CappedRunner(DB, timeout=TIMEOUT, memory_limit="4GB") as runner:
        tables = runner.con.execute(
            "SELECT schema_name, table_name FROM duckdb_tables() ORDER BY ALL"
        ).fetchall()
        for schema, table in tables:
            what = "count(*)" if schema == "main" else (
                "sha256(string_agg(t::VARCHAR, chr(10) ORDER BY t::VARCHAR))")  # fmt: skip
            value = runner.con.execute(f"SELECT {what} FROM {schema}.{table} AS t").fetchone()[0]
            lines.append(f"{schema}.{table} {value}\n")
    return hashlib.sha256("".join(lines).encode()).hexdigest()


def fingerprint(folder: Path) -> dict:
    """Những gì quyết định kết quả: câu hỏi, cách chấm, mã, KB, CSDL, mô hình."""
    return {
        "cau_hoi.jsonl": sha(folder / "cau_hoi.jsonl"),
        "chay.py": sha(Path(__file__)),
        "chung.py": sha(HERE.parent / "chung.py"),
        "docs": registration_sha(),
        "src/eth_nl2sql": sources_sha(),
        "uv.lock": sha(Path("uv.lock")),
        "knowledge_base": knowledge_base_version(KB_DIR, SENSES_DIR),
        "database": database_sha(),
        "llama-server": server_sha(),
        "model": sha(MODEL),
        "adapter": sha(LORA),
    }


def check_database(runner: SqlRunner) -> None:
    """Các cụm từ thuộc tính trong CSDL phải đúng là các cụm được duyệt trong tệp CSV."""
    loaded = runner.con.execute("SELECT count(*) FROM link.property_phrases").fetchone()[0]
    approved = len(property_senses.usable(SENSES_DIR).phrases)
    if loaded != approved:
        sys.exit(f"CSDL có {loaded} cụm từ, tệp CSV có {approved}: nạp lại KB trước")


def gold_record(q: dict) -> dict:
    return {"mentions": q["mentions"], "time": q["time"]}


# ---- kiem: chạy thử SQL chuẩn -------------------------------------------------------------------


def limit_tie(runner: SqlRunner, sql: str, addresses: dict) -> bool | None:
    """Dòng cuối được giữ và dòng đầu bị bỏ của `ORDER BY ... LIMIT k` có bằng nhau ở khoá xếp hạng
    đầu tiên không? None nếu câu không có LIMIT."""
    probe = sql
    for name in addresses:
        probe = probe.replace(f"{{{name}}}", f"('ph_{name}')")
    tree = sqlglot.parse_one(probe, read="duckdb")
    limit, order = tree.args.get("limit"), tree.args.get("order")
    if limit is None or order is None:
        return None
    k = int(limit.expression.name)
    key = order.expressions[0].this
    tree = tree.copy()
    tree.select(exp.alias_(key.copy(), "rank_key"), copy=False)
    tree.set("limit", None)
    ranked = tree.limit(k + 1).sql(dialect="duckdb")
    for name in addresses:
        ranked = ranked.replace(f"('ph_{name}')", f"{{{name}}}")
    run = runner.run(ranked, addresses)
    if not run.ok:
        raise SystemExit(f"không kiểm tra được hoà hạng: {run.error}\n{ranked}")
    return len(run.rows) > k and run.rows[k - 1][-1] == run.rows[k][-1]


def kiem(folder: Path) -> None:
    questions = jlines(folder / "cau_hoi.jsonl")
    ids = [q["id"] for q in questions]
    if len(set(ids)) != len(ids):
        sys.exit("trùng mã câu")
    linker = EntityLinker(load_resources(DB, KB_DIR, memory_limit="4GB"), class_rank="question")
    problems, out = [], {}
    with CappedRunner(DB, timeout=TIMEOUT, memory_limit="4GB") as runner:
        check_database(runner)
        for q in questions:
            if q["expect"] == "abstain":
                if not q.get("reason") or q.get("gold"):
                    problems.append(f"{q['id']}: câu phải từ chối cần `reason` và không có `gold`")
                continue
            addresses = linker.placeholder_addresses(gold_record(q))
            used = {name for name in addresses for g in q["gold"] if f"{{{name}}}" in g["sql"]}
            named = {m["placeholder"] for m in q["mentions"] if m.get("placeholder")}
            if named - used:
                problems.append(f"{q['id']}: SQL chuẩn không dùng {sorted(named - used)}")
            out[q["id"]] = []
            for g in q["gold"]:
                run = runner.run(g["sql"], addresses)
                tie = limit_tie(runner, g["sql"], addresses) if run.ok else None
                empty = run.ok and (not run.rows or all(v is None for row in run.rows for v in row))
                zero = run.ok and all(v == 0 for row in run.rows for v in row)
                for bad, what in ((not run.ok, run.error), (run.truncated, "quá nhiều dòng"),
                                  (empty, "kết quả rỗng"), (zero, "kết quả bằng 0"),
                                  (tie, "hoà hạng ở dòng cuối")):  # fmt: skip
                    if bad:
                        problems.append(f"{q['id']}: {what}")
                out[q["id"]].append({
                    "check": g["check"], "columns": run.columns, "rows": run.rows[:10],
                    "n_rows": len(run.rows), "seconds": round(run.seconds, 2),
                    "addresses": {k: len(v) for k, v in addresses.items()},
                })  # fmt: skip
                print(q["id"], g["check"], f"{len(run.rows)} dòng, {run.seconds:.1f} s",
                      run.rows[:2])  # fmt: skip
    out = {"cau_hoi.jsonl": sha(folder / "cau_hoi.jsonl"), "van_de": problems, "ket_qua": out}
    text = json.dumps(out, ensure_ascii=False, indent=1, default=str)
    (folder / "ket_qua_chuan.json").write_text(text + "\n")
    print(Counter((q["group"], q["lang"]) for q in questions))
    print("\n".join(problems) if problems else "SQL chuẩn: không có vấn đề")
    if problems:
        sys.exit(1)


# ---- khoa ---------------------------------------------------------------------------------------


def lock_id(folder: Path, now: dict) -> str:
    """Mã của khoá đang dùng; bộ cũ không khoá, dùng mã của dấu vết."""
    lock = folder / "khoa.json"
    text = lock.read_bytes() if lock.is_file() else json.dumps(now, sort_keys=True).encode()
    return hashlib.sha256(text).hexdigest()


def khoa(folder: Path, reason: str = "") -> None:
    """Khoá bộ câu. Khoá lại (ví dụ script lỗi) phải có lý do; khoá cũ được giữ, câu trả lời đã sinh
    cũng được giữ."""
    checked = folder / "ket_qua_chuan.json"
    checked = jload(checked) if checked.is_file() else {}
    if checked.get("cau_hoi.jsonl") != sha(folder / "cau_hoi.jsonl") or checked["van_de"]:
        sys.exit("SQL chuẩn chưa qua `kiem` với đúng tệp câu hỏi này")
    lock, trace = folder / "khoa.json", folder / "ket-qua/dau_vet.json"
    old = sorted(folder.glob("khoa.cu-*.json"))
    if (lock.is_file() or old or trace.parent.exists()) and not reason:
        sys.exit("đã khoá hoặc đã chạy; khoá lại phải ghi lý do")
    now = fingerprint(folder)
    if trace.is_file():
        check_same_system(jload(trace), now)
    previous = jload(lock) if lock.is_file() else jload(old[-1]) if old else {}
    stamp = {"khoa_luc": time.strftime("%Y-%m-%dT%H:%M:%S"), "ly_do_khoa_lai": reason or None,
             "doi_so_voi_khoa_cu": [k for k in now if previous and previous.get(k) != now[k]],
             "da_co_cau_tra_loi": trace.parent.exists()}  # fmt: skip
    if lock.is_file():
        lock.rename(folder / f"khoa.cu-{len(old) + 1}.json")
    text = json.dumps(stamp | now, ensure_ascii=False, indent=1)
    lock.write_text(text + "\n")
    print(text, "\nSHA256 của khoa.json:", sha(lock))


def check_same_system(trace: dict, now: dict) -> None:
    """Câu hỏi, hệ thống và mô hình phải là của lần chạy đầu tiên trên bộ này."""
    changed = [k for k in now if k not in MAY_CHANGE and trace.get(k) != now[k]]
    if changed:
        sys.exit(f"khác với lần chạy đã có trong ket-qua/: {changed}")


def check_lock(folder: Path) -> dict:
    now = fingerprint(folder)
    lock = folder / "khoa.json"
    if folder.name == "bo-moi":
        if not lock.is_file():
            sys.exit("bộ mới chưa khoá")
        locked = jload(lock)
        changed = [k for k in now if locked.get(k) != now[k]]
        if changed:
            sys.exit(f"khác với lúc khoá: {changed}")
    elif not (HERE / "bo-moi/khoa.json").is_file():
        sys.exit("khoá bộ mới trước khi chạy bộ cũ")
    return now


# ---- chay ---------------------------------------------------------------------------------------


def healthy() -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2) as r:
            return b'"ok"' in r.read()
    except OSError:
        return False


def start_server(adapter: Path | None, log: Path) -> subprocess.Popen:
    command = [str(LLAMA), "-m", str(MODEL)]
    if adapter:
        command += ["--lora", str(adapter)]
    command += ["-c", "8192", "-ngl", "99", "-fa", "on", "-np", "1", "--cache-ram", "0",
                "--port", str(PORT)]  # fmt: skip
    return subprocess.Popen(command, stdout=log.open("w"), stderr=subprocess.STDOUT)


def wait_ready(server: subprocess.Popen) -> None:
    for _ in range(300):
        if healthy():
            return
        if server.poll() is not None:
            sys.exit("llama-server dừng, xem llama-server.*.log")
        time.sleep(1)
    sys.exit("llama-server chưa sẵn sàng sau 300 s")


def run_cli(*argv) -> None:
    code = cli.main([str(a) for a in argv])
    if code:
        sys.exit(f"lệnh lỗi ({code}): {argv}")


def replies(path: Path) -> dict[str, list]:
    return {p["question_id"]: [a.get("reply") for a in p["attempts"]] for p in jlines(path)}


def recheck(name: str, adapter: Path | None, out: Path) -> None:
    """Vài prompt của tập phát triển phải cho đúng câu trả lời của lần chạy trước, với cùng mô hình,
    adapter và tham số sinh."""
    flags = ["--adapter", adapter] if adapter else []
    path = out / f"kiem-may.{name}.jsonl"
    run_cli("generate-sql", "--db", DB, "--prompts", DEV_PROMPTS, "--limit", RECHECK, *flags,
            "--output", path)  # fmt: skip
    check_meta(name, path)
    old = replies(PRED / "multi" / f"dev.predictions.prompts.{LOCKED[name]}.jsonl")
    now = replies(path)
    differ = [q for q in now if now[q] != old[q]]
    if differ:
        sys.exit(f"{name}: câu trả lời khác lần chạy trước: {differ}")
    print(f"{name}: {len(now)}/{len(now)} câu trả lời kiểm tra trùng lần chạy trước")


def check_meta(name: str, path: Path) -> None:
    """Mô hình, adapter và tham số sinh phải là của lần chạy tập kiểm tra hai tháng."""
    old = jload(PRED / "multi" / f"test.predictions.prompts.{LOCKED[name]}.jsonl.meta.json")
    now = jload(Path(f"{path}.meta.json"))

    def key(m: dict) -> dict:
        generation = {k: v for k, v in m["generation"].items() if k != "fixed_prefix_tokens"}
        adapter = m["adapter"] and (m["adapter"]["sha256"], m["adapter"]["scale"])
        return {"model": m["model_sha256"], "adapter": adapter, "generation": generation,
                "sql_timeout": m["sql_timeout"], "options": m["prompt_options"].get("schema"),
                "n_ctx": m["server"]["n_ctx"], "build": m["server"]["build_info"]}  # fmt: skip

    differ = {k: (v, key(old)[k]) for k, v in key(now).items() if v != key(old)[k]}
    if differ:
        sys.exit(f"{name}: cấu hình khác lần chạy tập kiểm tra: {differ}")


def chay(folder: Path) -> None:
    now = check_lock(folder)
    out = folder / "ket-qua"
    trace = out / "dau_vet.json"
    if trace.is_file():
        check_same_system(jload(trace), now)
    done = [n for n in CONFIGS if (out / f"{n}.jsonl.meta.json").is_file()]
    for name in done:
        check_meta(name, out / f"{name}.jsonl")
    if len(done) == len(CONFIGS):
        sys.exit("đã chạy đủ hai cấu hình; mỗi bộ chỉ chạy một lần")
    if healthy():
        sys.exit(f"cổng {PORT} đang bận")
    out.mkdir(exist_ok=True)
    with (out / "nhat_ky.txt").open("a") as f:
        when, lock = time.strftime("%Y-%m-%dT%H:%M:%S"), lock_id(folder, now)
        f.write(f"{when} bắt đầu, khoá {lock}, đã xong trước đó: {done}\n")
    if not trace.is_file():
        trace.write_text(json.dumps(now, ensure_ascii=False, indent=1) + "\n")
    cli.SqlRunner = CappedRunner
    with CappedRunner(DB, timeout=TIMEOUT, memory_limit="4GB") as runner:
        check_database(runner)
    questions = out / "cau_hoi.jsonl"
    linking, prompts = out / "lien_ket.jsonl", out / "prompt.jsonl"
    # kill thường phải tắt cả llama-server
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("bị dừng"))
    for name, adapter in CONFIGS.items():
        if name in done:
            continue
        path = out / f"{name}.jsonl"
        server = start_server(adapter, out / f"llama-server.{name}.log")
        try:
            wait_ready(server)
            recheck(name, adapter, out)
            if not Path(f"{prompts}.meta.json").is_file():
                # Chỉ mã câu và câu hỏi được đưa vào hệ thống.
                rows = [{"question_id": q["id"], "question": q["question"]}
                        for q in jlines(folder / "cau_hoi.jsonl")]  # fmt: skip
                text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
                questions.write_text(text)
                run_cli("link-question", "--db", DB, "--input", questions, "--output", linking)
                run_cli("build-prompts", "--db", DB, "--input", linking, "--output", prompts)
            flags = ["--adapter", adapter] if adapter else []
            run_cli("generate-sql", "--db", DB, "--prompts", prompts, "--linking", linking, *flags,
                    "--output", path)  # fmt: skip
        finally:
            server.terminate()
            server.wait()
        check_meta(name, path)


# ---- cham ---------------------------------------------------------------------------------------


def is_label(value) -> bool:
    """Tên, ngày, hoặc số của tháng 9 và tháng 10."""
    return isinstance(value, (str, date)) or value in (9, 10, 202609, 202610)


def labelled(gold: Execution, pred: Execution) -> bool:
    """Có một cột nhãn phân biệt mọi dòng, và các cột còn lại khớp SQL chuẩn (được thừa cột)."""
    if not pred.ok:
        return False
    for i in range(len(pred.columns)):
        labels = [row[i] for row in pred.rows]
        if len(set(labels)) < len(labels) or not all(map(is_label, labels)):
            continue
        rest = replace(pred, columns=pred.columns[:i] + pred.columns[i + 1:],
                       rows=[row[:i] + row[i + 1:] for row in pred.rows])  # fmt: skip
        if results_match(gold, rest, extra_columns=True):
            return True
    return False


def matches(check: str, gold: Execution, pred: Execution) -> bool:
    if check == "labelled":
        return labelled(gold, pred)
    return results_match(gold, pred, extra_columns=check == "loose")


def link_diff(q: dict, record: dict) -> dict:
    """Bộ liên kết đúng đích và đúng thời gian chưa? Câu chuẩn có `time` null hỏi về cả hai tháng:
    đúng khi bộ liên kết không gắn khoảng nào, hoặc gắn khoảng phủ cả hai tháng."""

    def targets(mentions: list[dict]) -> set:
        kept = [m for m in mentions if m["type"] in LINKED_TYPES]
        return {(m["type"], m["target"], m.get("top_n")) for m in kept}

    want, got = targets(q["mentions"]), targets(record["mentions"])
    nil = [m["text"] for m in record["mentions"] if m["type"] == "nil"]
    span = record["time"] and (record["time"]["start"], record["time"]["end"])
    if q["time"] is None:
        time_ok = span is None or (span[0] <= WHOLE_DATA[0] and span[1] >= WHOLE_DATA[1])
    else:
        time_ok = span == (q["time"]["start"], q["time"]["end"])
        time_ok = time_ok or (span is None and (q["time"]["start"], q["time"]["end"]) == WHOLE_DATA)
    return {"dung": want == got and not nil and time_ok, "thieu": sorted(map(str, want - got)),
            "thua": sorted(map(str, got - want)), "nil": nil,
            "thoi_gian": span, "thoi_gian_dung": time_ok}  # fmt: skip


def wilson(k: int, n: int, z: float = 1.959964) -> list[float]:
    p, d = k / n, 1 + z * z / n
    centre, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((centre - half) / d, 3), round((centre + half) / d, 3)]


def rate(rows: list[dict], key: str = "dung") -> dict:
    k, n = sum(r[key] for r in rows), len(rows)
    return {"dung": k, "so_cau": n, "ty_le": round(k / n, 4), "khoang_95": wilson(k, n)}


def score_all(folder: Path, questions: dict[str, dict]) -> dict[str, dict[str, dict]]:
    """{cấu hình: {mã câu: dòng điểm}}"""
    out = folder / "ket-qua"
    linker = EntityLinker(load_resources(DB, KB_DIR, memory_limit="4GB"), class_rank="question")
    records = {r["question_id"]: r for r in jlines(out / "lien_ket.jsonl")}
    prompts = {p["question_id"]: p for p in jlines(out / "prompt.jsonl")}
    scored: dict[str, dict[str, dict]] = {name: {} for name in CONFIGS}
    with CappedRunner(DB, timeout=TIMEOUT, memory_limit="4GB") as runner:
        gold_runs = {}
        for q in questions.values():
            if q["expect"] == "abstain":
                continue
            addresses = linker.placeholder_addresses(gold_record(q))
            runs = [(g["check"], runner.run(g["sql"], addresses)) for g in q["gold"]]
            if not all(run.ok for _, run in runs):
                sys.exit(f"{q['id']}: SQL chuẩn lỗi: {[run.error for _, run in runs]}")
            gold_runs[q["id"]] = runs
        for name in CONFIGS:
            for p in jlines(out / f"{name}.jsonl"):
                q, record = questions[p["question_id"]], records[p["question_id"]]
                addresses = linker.placeholder_addresses(record)
                answered = p["decision"] == "sql" and "skipped" not in p
                run = runner.run(p.get("sql"), addresses) if answered else None
                row = {"id": q["id"], "group": q["group"], "lang": q["lang"],
                       "quyet_dinh": p["decision"], "sql": p.get("sql")}  # fmt: skip
                if q["expect"] == "abstain":
                    right = p["decision"] != "sql"
                    row |= {"dung": right, "chat": right, "long": right,
                            "loai": "từ chối đúng" if right else "không từ chối"}  # fmt: skip
                elif run is None:
                    row |= {"dung": False, "chat": False, "long": False, "loai": "từ chối sai"}
                else:
                    golds = gold_runs[q["id"]]
                    right = any(matches(check, g, run) for check, g in golds)
                    strict = any(results_match(g, run) for _, g in golds)
                    loose = any(results_match(g, run, extra_columns=True) for _, g in golds)
                    row |= {"dung": right, "chat": strict, "long": loose,
                            "loai": "đúng" if right else run.error_kind or "sai kết quả"}
                if run is not None:
                    row |= {"loi_sql": run.error, "cot": run.columns, "ket_qua": run.rows[:10],
                            "so_dong": len(run.rows), "giay": round(run.seconds, 1)}  # fmt: skip
                if p["decision"] != "sql":
                    row["tra_loi"] = prompts[q["id"]].get("answer")
                if q["expect"] == "sql":
                    row["lien_ket"] = link_diff(q, record)
                scored[name][q["id"]] = row
    return scored


def read_scores(folder: Path) -> dict[str, dict[str, dict]]:
    return {name: {r["id"]: r for r in jlines(folder / f"{name}.jsonl")} for name in CONFIGS}


def cham(folder: Path) -> None:
    now = check_lock(folder)
    out = folder / "ket-qua"
    questions = {q["id"]: q for q in jlines(folder / "cau_hoi.jsonl")}
    trace = jload(out / "dau_vet.json")
    check_same_system(trace, now)
    for name in CONFIGS:
        check_meta(name, out / f"{name}.jsonl")
    scored = score_all(folder, questions)
    if any(set(rows) != set(questions) for rows in scored.values()):
        sys.exit("thiếu câu trong kết quả")
    current = f"cham-{lock_id(folder, now)[:8]}"
    if (out / current).is_dir():
        first = read_scores(out / current)
        changed = [(name, i) for name in CONFIGS for i in questions
                   if first[name][i]["dung"] != scored[name][i]["dung"]]  # fmt: skip
        print(f"đã chấm với khoá này, giữ điểm lần đầu; câu có điểm khác ở lần này: {changed}")
        scored = first
    else:
        part = out / f"{current}.dang-ghi"
        part.mkdir(exist_ok=True)
        for name, rows in scored.items():
            lines = [json.dumps(r, ensure_ascii=False, default=str) for r in rows.values()]
            (part / f"{name}.jsonl").write_text("\n".join(lines) + "\n")
        part.rename(out / current)
        # đọc lại để tổng hợp từ đúng dữ liệu đã ghi
        scored = read_scores(out / current)
    summary = {name: summarize(list(rows.values())) for name, rows in scored.items()}
    # Nhóm C không so: từ chối là việc của bộ liên kết, trước khi gọi mô hình.
    marks = [{i: r["dung"] for i, r in scored[name].items()} for name in CONFIGS]
    summary["3b-lora so với 3b (McNemar)"] = {
        part: mcnemar(*marks, ids=[i for i, q in questions.items() if q["group"] in part])
        for part in ("A+B", "A", "B")
    }
    old_path = folder / "ket_qua_2026-11-29.json"
    if old_path.is_file():
        old = jload(old_path)["dung"]
        summary["lần thử 2026-11-29"] = {
            when: {name: {g: sum(v for i, v in marks.items() if g in ("tất cả", i[0]))
                          for g in ("A", "B", "C", "tất cả")} for name, marks in runs.items()}
            for when, runs in old.items()
        }  # fmt: skip
        summary["đổi so với sau khi sửa"] = {
            name: {i: "sai → đúng" if r["dung"] else "đúng → sai" for i, r in scored[name].items()
                   if r["dung"] != old["sau_khi_sua"][name][i]} for name in CONFIGS
        }  # fmt: skip
    path = OUT / "cau_tu_do.json"
    everything = jload(path) if path.is_file() else {}
    others = {
        d.name: {n: sum(r["dung"] for r in rows.values()) for n, rows in read_scores(d).items()}
        for d in sorted(out.glob("cham-*"))
        if d.name != current and not d.name.endswith(".dang-ghi")
    }
    head = {"so_cau": len(questions), "dau_vet": trace, "lan_cham": current,
            "tong_diem_cua_lan_cham_khac": others}  # fmt: skip
    everything[folder.name] = head | summary
    dump(path.name, dict(sorted(everything.items())))
    for name in CONFIGS:
        s = summary[name]
        print(name, {g: f"{v['dung']}/{v['so_cau']}" for g, v in s["theo nhóm"].items()},
              f"tổng {s['tất cả']['dung']}/{s['tất cả']['so_cau']}", s["loại"])  # fmt: skip
        for r in scored[name].values():
            if not r["dung"]:
                print("  ", r["id"], r["loai"], str(r.get("loi_sql") or r.get("ket_qua"))[:90])


def summarize(rows: list[dict]) -> dict:
    answerable = [r for r in rows if r["group"] != "C"]
    linked = [r for r in answerable if r["lien_ket"]["dung"]]
    unlinked = [r for r in answerable if not r["lien_ket"]["dung"]]
    return {
        "tất cả": rate(rows),
        "A+B": rate(answerable),
        "theo nhóm": {g: rate([r for r in rows if r["group"] == g]) for g in "ABC"},
        "theo ngôn ngữ": {k: rate([r for r in rows if r["lang"] == k]) for k in ("vi", "en")},
        "A+B, mọi câu chấm strict": rate(answerable, "chat"),
        "A+B, mọi câu chấm loose": rate(answerable, "long"),
        "A+B, liên kết đúng": rate(linked) if linked else None,
        "A+B, liên kết sai": rate(unlinked) if unlinked else None,
        "chậm, từ 20 s": [r["id"] for r in rows if r.get("giay", 0) >= 20],
        "loại": dict(Counter(r["loai"] for r in rows).most_common()),
    }


def main() -> None:
    commands = {"kiem": kiem, "khoa": khoa, "chay": chay, "cham": cham}
    args = sys.argv[1:]
    if len(args) < 2 or args[0] not in commands or args[1] not in ("cu", "moi"):
        sys.exit("dùng: chay.py {kiem|khoa|chay|cham} {cu|moi} [lý do khoá lại]")
    os.chdir(REPO)
    folder = (HERE / f"bo-{args[1]}").relative_to(REPO)
    commands[args[0]](folder, *([" ".join(args[2:])] if args[0] == "khoa" else []))


if __name__ == "__main__":
    main()
