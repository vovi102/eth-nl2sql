"""Đường cơ sở không liên kết thực thể A1, A2, A3 (việc 10; docs/baseline-no-linker.md).

So ba đường cơ sở với hệ thống chính (3B giai đoạn 1, không LoRA) trên tập kiểm tra hai tháng, và
tính lại cùng các số trên dev để tự kiểm: số dev phải trùng số đã ghi trong
docs/baseline-no-linker.md (`DEV_DOCS`), nếu không script dừng. Với mỗi tập:

- EX của mặc định, A1, A2, A3: mọi câu, câu trả lời được, (tập kiểm tra) bản bỏ 15 câu có prompt
  mặc định đổi sau ngày 2–3/12 (`CHANGED_AFTER_DEC_2`); theo nhóm của manifest (token, thực thể,
  ví, lớp, mơ hồ, không có tên, NIL, không hỗ trợ) và theo mẫu gần/xa (train/manifest.json,
  leakage.held_out);
- McNemar chính xác theo câu và kiểm định theo mẫu (`cluster` của kiem_dinh_theo_mau.py); trên tập
  kiểm tra, số theo mẫu phải trùng ket-qua/kiem_dinh_theo_mau.json, và p hoán vị của bốn phép so
  sánh chính được hiệu chỉnh Holm như dự đăng ký;
- A2, A3: số truy vấn dùng `link.*`; tập địa chỉ mà truy vấn tra ra (truy vấn con chạy riêng, phép
  nối với bảng `link.*` dựng lại thành truy vấn riêng, danh sách địa chỉ viết sẵn) so với tập
  địa chỉ của nhãn chuẩn cho từng cụm có đích KB; loại lỗi thực thi (cột, bảng không có...);
- token có tên dùng chung (tên chuẩn hoá ứng với từ 2 địa chỉ trở lên trong `tokens_by_norm`):
  số đúng của bộ liên kết, hệ thống chính, A2, A3; số truy vấn dùng `callers`; số địa chỉ chép từ
  khối Candidates của A3;
- độ phủ truy hồi của A3: đích đúng có trong khối, và nằm trong các đích hiện ra;
- `repair_skipped`, thời gian mỗi câu (file meta của lần chạy).

Mở CSDL hai tháng chỉ để đọc (bảng `link.*` cho bộ liên kết, và để chạy riêng các truy vấn con của
câu SQL đường cơ sở, giới hạn 30 s mỗi truy vấn như bộ chấm). Không chạy khi llama-server hay lần
chạy tập kiểm tra đang chạy. Ghi ket-qua/duong_co_so.json. Không đọc archive/.
Chạy (từ thư mục repo): uv run python thesis/thesis-report/phan-tich/duong_co_so.py
"""

from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import sqlglot
from sqlglot import exp

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from chung import ADDRESS_RE, DATA, M3, OUT, PRED, dump, jlines, jload, mcnemar  # noqa: E402
from kiem_dinh_theo_mau import BASELINE_TAGS, CHANGED_AFTER_DEC_2, cluster  # noqa: E402

from eth_nl2sql.knowledge.entities import normalize_alias  # noqa: E402
from eth_nl2sql.linking.linker import EntityLinker  # noqa: E402
from eth_nl2sql.linking.resources import load_resources  # noqa: E402
from eth_nl2sql.sql.execution import SqlRunner  # noqa: E402
from eth_nl2sql.sql.retrieval import MAX_TARGETS, Retriever  # noqa: E402

DB = DATA / "db" / "ethereum_2026-09_2026-10.duckdb"
KB_DIR = DATA / "entity_knowledge_base"
BENCH = DATA / "benchmark-multi"
RUNS = {"mặc định": PRED / "multi" / f"{{split}}.predictions.prompts.{M3}"}
RUNS |= {
    code: PRED / "baseline" / f"{{split}}.predictions.prompts.{tag}.{M3}"
    for code, tag in BASELINE_TAGS.items()
}
CODES = ("A1", "A2", "A3")
KB_TYPES = (
    "entity",
    "address",
    "class",
    "token",
)  # cụm có đích KB (không tính NIL, địa chỉ viết sẵn)
GROUPS = ("token", "entity", "address", "class", "ambiguous", "plain", "nil", "unsupported")
# (trước, sau): bốn phép chính của dự đăng ký, rồi phép phụ mặc định -> A1
PRIMARY = (("mặc định", "A2"), ("mặc định", "A3"), ("A2", "A3"), ("A1", "A2"))
COMPARISONS = PRIMARY + (("mặc định", "A1"),)
LINK_RE = re.compile(r"\blink\s*\.\s*(\w+)", re.I)

# Số dev đã ghi trong docs/baseline-no-linker.md (mục "Kết quả dev" và "Kết quả dev của A3").
DEV_DOCS = {
    "ex": {"mặc định": (161, 145), "A1": (33, 25), "A2": (39, 31), "A3": (52, 44)},
    "group_A3": {
        "entity": 12,
        "address": 6,
        "token": 2,
        "class": 0,
        "ambiguous": 1,
        "plain": 23,
        "unsupported": 8,
        "nil": 0,
    },
    "group_A2": {
        "entity": 9,
        "address": 0,
        "token": 0,
        "class": 0,
        "ambiguous": 0,
        "plain": 22,
        "unsupported": 8,
        "nil": 0,
    },
    "recall": {"in_block": 178, "shown": 143, "mentions": 179},
    "recall_shown_by_type": {
        "entity": [50, 50],
        "address": [41, 41],
        "class": [28, 28],
        "token": [24, 60],
    },
    "shared_tokens": {"mentions": 54, "linker": 52, "mặc định": 42, "A2": 0, "A3": 1},
    "a3_copy_shared": {"copied": 23, "token_address": 7, "correct": 1},
    "a3_copy_all": {"copied": 45, "gold_address": 25, "correct": 9},
    "repair_skipped_A3": 3,
}


def load_split(split: str) -> dict:
    gold = {r["question_id"]: r for r in jlines(BENCH / f"{split}.jsonl")}
    templates = jload(BENCH / "manifest.json")["templates"]
    held = jload(DATA / "train" / "manifest.json")["leakage"]["held_out"]
    near = {t for t, b in held.items() if b["near"]}
    runs = {}
    for name, stem in RUNS.items():
        base = Path(str(stem).format(split=split))
        if not Path(f"{base}.ex-details.jsonl").is_file():
            runs[name] = None
            continue
        runs[name] = {
            "details": {r["question_id"]: r for r in jlines(Path(f"{base}.ex-details.jsonl"))},
            "preds": {r["question_id"]: r for r in jlines(Path(f"{base}.jsonl"))},
            "meta": jload(Path(f"{base}.jsonl.meta.json")),
            "report": jload(Path(f"{base}.ex.json")),
        }
        if list(runs[name]["details"]) != list(gold) or list(runs[name]["preds"]) != list(gold):
            raise SystemExit(f"{base}: không đủ đúng các câu của {split}")
    prompts = {
        code: {
            r["question_id"]: r
            for r in jlines(DATA / "prompts-multi" / f"{split}.predictions.prompts.{tag}.jsonl")
        }
        for code, tag in BASELINE_TAGS.items()
    }
    linking = {
        r["question_id"]: r for r in jlines(DATA / "linking-multi" / f"{split}.predictions.jsonl")
    }
    return {
        "split": split,
        "gold": gold,
        "group": {q: templates[g["template_id"]]["group"] for q, g in gold.items()},
        "near": near,
        "runs": runs,
        "prompts": prompts,
        "linking": linking,
    }


def frac(hits: list[bool]) -> dict:
    return {
        "dung": sum(hits),
        "n": len(hits),
        "ex": round(sum(hits) / len(hits), 4) if hits else None,
    }


def ex_tables(S: dict) -> dict:
    gold, runs = S["gold"], S["runs"]
    answerable = [q for q, g in gold.items() if g["gold_sql"]]
    sets = {"tat_ca": list(gold), "tra_loi_duoc": answerable}
    if S["split"] == "test":
        sets["tra_loi_duoc_bo_15"] = [q for q in answerable if q not in CHANGED_AFTER_DEC_2]
    sets["khong_tra_loi_duoc"] = [q for q, g in gold.items() if not g["gold_sql"]]
    out = {}
    for name, run in runs.items():
        if run is None:
            out[name] = "chua_chay"
            continue
        c = {q: bool(d["correct"]) for q, d in run["details"].items()}
        row = {k: frac([c[q] for q in ids]) for k, ids in sets.items()}
        row["theo_nhom"] = {g: frac([c[q] for q in gold if S["group"][q] == g]) for g in GROUPS}
        row["gan_xa"] = {
            "gan": frac([c[q] for q in answerable if gold[q]["template_id"] in S["near"]]),
            "xa": frac([c[q] for q in answerable if gold[q]["template_id"] not in S["near"]]),
        }
        row["loai_ket_qua"] = dict(Counter(d["kind"] for d in run["details"].values()))
        rep = run["report"]  # tự kiểm: cùng số với báo cáo của evaluate-sql
        if (rep["overall"]["correct"], rep["answerable"]["correct"]) != (
            row["tat_ca"]["dung"],
            row["tra_loi_duoc"]["dung"],
        ):
            raise SystemExit(f"{name}: số đúng khác báo cáo evaluate-sql")
        for g in GROUPS:
            if (
                g in rep["by_group"]
                and rep["by_group"][g]["correct"] != row["theo_nhom"][g]["dung"]
            ):
                raise SystemExit(f"{name}: nhóm {g} khác báo cáo evaluate-sql")
        out[name] = row
    return out


def holm(pvalues: dict[str, float]) -> dict[str, float]:
    """p đã hiệu chỉnh Holm–Bonferroni (đơn điệu, chặn ở 1)."""
    order = sorted(pvalues, key=pvalues.get)
    m, running, out = len(order), 0.0, {}
    for i, k in enumerate(order):
        running = max(running, min(1.0, (m - i) * pvalues[k]))
        out[k] = running
    return out


def tests(S: dict) -> dict:
    gold, runs = S["gold"], S["runs"]
    tpl = {q: g["template_id"] for q, g in gold.items()}
    answerable = sorted(q for q, g in gold.items() if g["gold_sql"])
    sets = {f"{len(answerable)} câu": answerable}
    if S["split"] == "test":
        kept = [q for q in answerable if q not in CHANGED_AFTER_DEC_2]
        sets[f"{len(kept)} câu, bỏ 15 câu đã đổi"] = kept
        stored = jload(OUT / "kiem_dinh_theo_mau.json")["duong_co_so"]
    out: dict = {}
    for label, ids in sets.items():
        out[label] = {}
        for before, after in COMPARISONS:
            if runs[before] is None or runs[after] is None:
                continue
            a = {q: bool(d["correct"]) for q, d in runs[before]["details"].items()}
            b = {q: bool(d["correct"]) for q, d in runs[after]["details"].items()}
            got = cluster(a, b, tpl, ids)
            m = mcnemar(a, b, ids)
            assert (m["better"], m["worse"], m["p"]) == (
                got["tot_len"],
                got["xau_di"],
                got["p_cau"],
            )
            key = f"{before} -> {after}"
            if (
                S["split"] == "test"
            ):  # phải trùng kiem_dinh_theo_mau.json (chạy lại trước script này)
                saved = stored.get(f"{key} (3B, {label})")
                if saved != got:
                    raise SystemExit(
                        f"{key} ({label}): khác kiem_dinh_theo_mau.json; chạy lại nó trước"
                    )
            out[label][key] = got
        primary = {
            f"{a} -> {b}": out[label][f"{a} -> {b}"]["p_hoan_vi"]
            for a, b in PRIMARY
            if f"{a} -> {b}" in out[label]
        }
        if len(primary) == len(PRIMARY):
            for k, p in holm(primary).items():
                out[label][k]["p_hoan_vi_holm"] = p
    return out


# ---- truy vấn của A2, A3 ------------------------------------------------------------------------


def final_sql(pred: dict) -> str | None:
    return pred.get("sql") if pred["decision"] == "sql" else None


def link_usage(S: dict, code: str) -> dict:
    run = S["runs"][code]
    tables: Counter[str] = Counter()
    used, used_correct, callers = 0, 0, 0
    for q, p in run["preds"].items():
        sql = final_sql(p)
        if not sql:
            continue
        names = {t.lower() for t in LINK_RE.findall(sql)}
        if names:
            used += 1
            used_correct += bool(run["details"][q]["correct"])
            tables.update(names)
        callers += bool(re.search(r"\bcallers\b", sql, re.I))
    sql_questions = sum(1 for p in run["preds"].values() if final_sql(p))
    return {
        "cau_sql": sql_questions,
        "dung_link": used,
        "dung_link_dung": used_correct,
        "theo_bang": dict(tables.most_common()),
        "dung_callers": callers,
    }


COLUMN_RES = (
    re.compile(r'Referenced column "([^"]+)" not found'),
    re.compile(r'does not have a column named "([^"]+)"'),
    re.compile(r'Values list "[^"]+" does not have a column named "([^"]+)"'),
)


def error_type(error: str) -> str:
    for rx in COLUMN_RES:
        m = rx.search(error)
        if m:
            return f"cột không có: {m.group(1).split('.')[-1]}"
    m = re.search(r"Table with name (\S+) does not exist", error)
    if m:
        return f"bảng không có: {m.group(1)}"
    if re.search(r"aggregate", error, re.I) and re.search(r"WHERE", error):
        return "hàm gộp trong WHERE"
    if "must appear in the GROUP BY" in error:
        return "cột không có trong GROUP BY"
    if "No function matches" in error:
        return "hàm sai kiểu"
    if "Conversion Error" in error or "Could not convert" in error:
        return "đổi kiểu"
    return "khác: " + error.split("\n")[0][:80]


def error_types(S: dict, code: str) -> dict:
    run = S["runs"][code]
    kinds: Counter[str] = Counter()
    for q, d in run["details"].items():
        if d["kind"] == "execution":
            attempts = run["preds"][q].get("attempts") or []
            kinds[error_type(attempts[-1].get("error") or "") if attempts else "không có lượt"] += 1
    return dict(kinds.most_common())


def conjuncts(node: exp.Expression | None) -> list[exp.Expression]:
    if node is None:
        return []
    return list(node.flatten()) if isinstance(node, exp.And) else [node]


def join_lookups(sel: exp.Select) -> list[str]:
    """Phép tra địa chỉ viết bằng phép nối với bảng `link.*` (không có SELECT con riêng), ví dụ
    `FROM transactions t JOIN link.entity_addresses ea ON t.from_address = ea.address WHERE
    ea.name_tag = 'X'`. Với mỗi cột `link.*` được so bằng với cột của bảng khác trong ON/WHERE,
    dựng `SELECT DISTINCT <cột đó> FROM <các bảng link.* của SELECT> WHERE <các điều kiện chỉ nhắc
    tới bảng link.*>`. Điều kiện có cột không ghi tên bảng hay có truy vấn con thì bỏ qua."""
    frm = sel.args.get("from_")
    tables = ([frm.this] if frm is not None else []) + [j.this for j in sel.args.get("joins") or []]
    tables = [t for t in tables if isinstance(t, exp.Table)]
    link = {t.alias_or_name: t for t in tables if t.db.lower() == "link"}
    if not link:
        return []
    conds = conjuncts(sel.args["where"].this if sel.args.get("where") else None)
    for j in sel.args.get("joins") or []:
        conds += conjuncts(j.args.get("on"))
    link_only, used = [], set()
    for c in conds:
        cols = list(c.find_all(exp.Column))
        if not cols or c.find(exp.Select) or any(not col.table for col in cols):
            continue
        if all(col.table in link for col in cols):
            link_only.append(c)
        elif isinstance(c, exp.EQ) and all(isinstance(s, exp.Column) for s in (c.left, c.right)):
            for s, o in ((c.left, c.right), (c.right, c.left)):
                if s.table in link and o.table not in link:
                    used.add((s.table, s.name))
    if not link_only:
        return []
    sources = ", ".join(t.sql(dialect="duckdb") for t in link.values())
    where = " AND ".join(c.sql(dialect="duckdb") for c in link_only)
    return [
        f"SELECT DISTINCT {alias}.{col} FROM {sources} WHERE {where}" for alias, col in sorted(used)
    ]


def address_sets(sql: str, runner: SqlRunner) -> dict:
    """Các tập địa chỉ mà câu SQL dùng: danh sách địa chỉ viết sẵn (IN (...), = '0x...'), kết quả
    của từng SELECT con chạy riêng (kèm WITH của câu ngoài), và phép tra bằng phép nối với bảng
    `link.*` (`join_lookups`), khi kết quả là một cột toàn địa chỉ."""
    out = {
        "viet_san": [],
        "truy_van_con": [],
        "noi_bang": [],
        "con_chay_duoc": 0,
        "con_khong_chay": 0,
        "con_rong": 0,
        "noi_chay_duoc": 0,
        "noi_khong_chay": 0,
    }
    try:
        tree = sqlglot.parse_one(sql, read="duckdb")
    except sqlglot.errors.SqlglotError:  # ParseError, TokenError
        out["khong_doc_duoc"] = True
        return out
    for node in tree.find_all(exp.In):
        lits = {
            e.this.lower()
            for e in node.expressions
            if isinstance(e, exp.Literal) and e.is_string and ADDRESS_RE.fullmatch(e.this)
        }
        if lits:
            out["viet_san"].append(frozenset(lits))
    for node in tree.find_all(exp.EQ):
        for side in (node.left, node.right):
            if isinstance(side, exp.Literal) and side.is_string and ADDRESS_RE.fullmatch(side.this):
                out["viet_san"].append(frozenset({side.this.lower()}))
    with_ = tree.args.get("with_")
    for sel in tree.find_all(exp.Select):
        if sel is tree:
            continue
        q = sel.copy()
        if with_ is not None and q.args.get("with_") is None:
            q.set("with_", with_.copy())
        ran = runner.run(q.sql(dialect="duckdb"), {})
        if not ran.ok:
            out["con_khong_chay"] += 1
            continue
        out["con_chay_duoc"] += 1
        if len(ran.columns) != 1 or ran.truncated:
            continue
        values = [r[0] for r in ran.rows]
        if not values:
            out["con_rong"] += 1
            out["truy_van_con"].append(frozenset())
        elif all(isinstance(v, str) and ADDRESS_RE.fullmatch(v) for v in values):
            out["truy_van_con"].append(frozenset(v.lower() for v in values))
    for sel in tree.find_all(exp.Select):
        for lookup in join_lookups(sel):
            q = sqlglot.parse_one(lookup, read="duckdb")
            if with_ is not None:
                q.set("with_", with_.copy())
            ran = runner.run(q.sql(dialect="duckdb"), {})
            if not ran.ok:
                out["noi_khong_chay"] += 1
                continue
            out["noi_chay_duoc"] += 1
            values = [r[0] for r in ran.rows]
            if ran.truncated or not all(
                isinstance(v, str) and ADDRESS_RE.fullmatch(v) for v in values
            ):
                continue
            out["noi_bang"].append(frozenset(v.lower() for v in values))
    return out


def gold_sets(linker: EntityLinker, g: dict) -> list[tuple[dict, frozenset]]:
    """(cụm, tập địa chỉ của nhãn chuẩn) cho mỗi cụm có đích KB."""
    out = []
    for m in g["mentions"]:
        if m["type"] not in KB_TYPES:
            continue
        if m["type"] == "entity":
            addrs = linker.resources.addresses_of(m["target"])
        elif m["type"] == "class":
            members = linker.class_members(m["target"], m["top_n"], linker.rank_window(g))
            addrs = [a for _, adds in members for a in adds]
        else:
            addrs = [m["target"]]
        out.append((m, frozenset(a.lower() for a in addrs)))
    return out


SOURCES = ("truy_van_con", "noi_bang", "viet_san")  # thứ tự ưu tiên khi đếm nguồn của một khớp


def lookups(S: dict, code: str, linker: EntityLinker, runner: SqlRunner) -> dict:
    """Tập địa chỉ tra ra so với nhãn chuẩn, từng cụm có đích KB của câu trả lời được."""
    run = S["runs"][code]
    mention = defaultdict(Counter)  # loại cụm -> {khop, giao, khong}
    by_source: Counter[str] = Counter()
    questions = Counter()
    sub = Counter()
    rows = []
    for q, g in S["gold"].items():
        if not g["gold_sql"]:
            continue
        golds = gold_sets(linker, g)
        if not golds:
            continue
        sql = final_sql(run["preds"][q])
        found = (
            address_sets(sql, runner)
            if sql
            else {"viet_san": [], "truy_van_con": [], "noi_bang": []}
        )
        for k in ("con_chay_duoc", "con_khong_chay", "con_rong", "noi_chay_duoc", "noi_khong_chay"):
            sub[k] += found.get(k, 0)
        sub["khong_doc_duoc"] += bool(found.get("khong_doc_duoc"))
        sets = [("viet_san", s) for s in found["viet_san"]]
        sets += [("truy_van_con", s) for s in found["truy_van_con"]]
        sets += [("noi_bang", s) for s in found["noi_bang"]]
        outcome = []
        for m, want in golds:
            exact = [src for src, s in sets if s == want]
            if exact:
                mention[m["type"]]["khop"] += 1
                by_source[next(k for k in SOURCES if k in exact)] += 1
                outcome.append("khop")
            elif any(s & want for _, s in sets):
                mention[m["type"]]["giao"] += 1
                outcome.append("giao")
            else:
                mention[m["type"]]["khong"] += 1
                outcome.append("khong")
        all_exact = all(o == "khop" for o in outcome)
        questions["cau"] += 1
        questions["moi_cum_khop"] += all_exact
        questions["co_cum_khop"] += any(o == "khop" for o in outcome)
        questions["moi_cum_khop_va_dung"] += all_exact and bool(run["details"][q]["correct"])
        questions["dung"] += bool(run["details"][q]["correct"])
        rows.append(
            {
                "q": q,
                "nhom": S["group"][q],
                "cum": outcome,
                "dung": bool(run["details"][q]["correct"]),
            }
        )
    return {
        "cau": dict(questions),
        "cum_theo_loai": {k: dict(v) for k, v in mention.items()},
        "khop_theo_nguon": dict(by_source),
        "truy_van_con": dict(sub),
        "tung_cau": rows,
    }


def candidate_addresses(prompt: dict) -> set[str]:
    if not prompt.get("messages"):  # câu không gửi tới mô hình (quyết định khác sql)
        return set()
    text = prompt["messages"][-1]["content"]
    m = re.search(r"### Candidates\n(.*?)(?:\n###|\Z)", text, re.S)
    return {a.lower() for a in ADDRESS_RE.findall(m.group(1))} if m else set()


def sql_addresses(sql: str | None) -> set[str]:
    return {a.lower() for a in ADDRESS_RE.findall(sql or "")}


def shared_tokens(S: dict, resources) -> dict:
    """Cụm token của câu trả lời được có tên chuẩn hoá ứng với >= 2 địa chỉ trong tokens_by_norm."""
    gold, runs, linking = S["gold"], S["runs"], S["linking"]
    rows = []
    for q, g in gold.items():
        if not g["gold_sql"]:
            continue
        for m in g["mentions"]:
            if m["type"] != "token":
                continue
            n = len(resources.tokens_by_norm.get(normalize_alias(m["text"]), ()))
            if n < 2:
                continue
            linked = [x for x in linking[q]["mentions"] if x["span"] == m["span"]]
            rows.append(
                {
                    "q": q,
                    "cum": m["text"],
                    "so_token": n,
                    "dich": m["target"],
                    "lien_ket": bool(linked) and linked[0].get("target") == m["target"],
                }
            )
    out = {
        "cum": len(rows),
        "cau": len({r["q"] for r in rows}),
        "so_token_moi_ten": [
            min((r["so_token"] for r in rows), default=0),
            max((r["so_token"] for r in rows), default=0),
        ],
        "lien_ket_dung": sum(r["lien_ket"] for r in rows),
    }
    for name, run in runs.items():
        if run is None:
            continue
        out[name] = sum(bool(run["details"][r["q"]]["correct"]) for r in rows)
        if name in ("A2", "A3"):
            out[f"{name}_dung_callers"] = sum(
                bool(re.search(r"\bcallers\b", final_sql(run["preds"][r["q"]]) or "", re.I))
                for r in rows
            )
    if runs.get("A3"):
        copied = token_ok = correct = 0
        for r in rows:
            sql = final_sql(S["runs"]["A3"]["preds"][r["q"]])
            got = sql_addresses(sql) & candidate_addresses(S["prompts"]["A3"][r["q"]])
            if got:
                copied += 1
                token_ok += r["dich"].lower() in sql_addresses(sql)
                correct += bool(S["runs"]["A3"]["details"][r["q"]]["correct"])
        out["A3_chep_candidates"] = {
            "chep": copied,
            "co_dia_chi_token_dung": token_ok,
            "dung": correct,
        }
    out["tung_cum"] = rows
    return out


def a3_copy_all(S: dict, linker: EntityLinker) -> dict:
    """Trên mọi câu SQL của A3: số truy vấn chép địa chỉ từ khối Candidates, trong đó số truy vấn có
    địa chỉ của nhãn chuẩn (token, ví hay địa chỉ của thực thể), và số truy vấn đúng."""
    run = S["runs"]["A3"]
    copied = gold_hit = correct = 0
    for q, p in run["preds"].items():
        sql = final_sql(p)
        got = sql_addresses(sql) & candidate_addresses(S["prompts"]["A3"][q])
        if not got:
            continue
        copied += 1
        want = set().union(*(s for _, s in gold_sets(linker, S["gold"][q])))
        gold_hit += bool(sql_addresses(sql) & want)
        correct += bool(run["details"][q]["correct"])
    return {"chep": copied, "co_dia_chi_nhan_chuan": gold_hit, "dung": correct}


def recall(S: dict, retriever: Retriever) -> dict:
    """Đích đúng của mỗi cụm có đích KB nằm trong khối Candidates (mọi đích của các tên giữ lại), và
    trong MAX_TARGETS đích hiện ra; tính trên mọi câu (cả câu không trả lời được)."""
    by_type = defaultdict(lambda: [0, 0, 0])  # [trong khối, hiện ra, số cụm]
    for g in S["gold"].values():
        kb = [m for m in g["mentions"] if m["type"] in KB_TYPES]
        if not kb:
            continue
        cands = retriever.candidates(g["question"])
        for m in kb:
            want = (m["type"], m["target"])
            by_type[m["type"]][0] += any(want in c.targets for c in cands)
            by_type[m["type"]][1] += any(want in c.targets[:MAX_TARGETS] for c in cands)
            by_type[m["type"]][2] += 1
    total = [sum(v[i] for v in by_type.values()) for i in range(3)]
    return {
        "trong_khoi": total[0],
        "hien_ra": total[1],
        "cum": total[2],
        "theo_loai": {
            k: {"trong_khoi": v[0], "hien_ra": v[1], "cum": v[2]}
            for k, v in sorted(by_type.items())
        },
    }


def timing(S: dict) -> dict:
    out = {}
    for name, run in S["runs"].items():
        if run is None:
            continue
        s = run["meta"]["summary"]
        out[name] = {
            "bat_dau": run["meta"]["started"],
            "giay": run["meta"]["wall_seconds"],
            "giay_moi_cau": round(s["seconds_per_question"], 2),
            "cau_sql": s["decisions"].get("sql"),
            "hoi_lai": s.get("repaired"),
            "repair_skipped": s.get("repair_skipped"),
            "max_tokens": run["meta"]["generation"]["max_tokens"],
        }
    return out


def analyse(split: str, linker: EntityLinker, runner: SqlRunner, retriever: Retriever) -> dict:
    S = load_split(split)
    R: dict = {"ex": ex_tables(S), "kiem_dinh": tests(S), "thoi_gian": timing(S)}
    R["dung_link"], R["loi_thuc_thi"], R["tra_dia_chi"] = {}, {}, {}
    for code in CODES:
        if S["runs"][code] is None:
            continue
        R["loi_thuc_thi"][code] = error_types(S, code)
        if code in ("A2", "A3"):
            R["dung_link"][code] = link_usage(S, code)
            R["tra_dia_chi"][code] = lookups(S, code, linker, runner)
    R["token_ten_chung"] = shared_tokens(S, linker.resources)
    if S["runs"]["A3"] is not None:
        R["a3_chep_candidates"] = a3_copy_all(S, linker)
    R["do_phu_truy_hoi_a3"] = recall(S, retriever)
    R["chua_chay"] = [k for k, v in S["runs"].items() if v is None]
    return R


def check_dev(R: dict) -> None:
    """Số dev phải trùng số đã ghi trong docs/baseline-no-linker.md."""
    got = {k: (R["ex"][k]["tat_ca"]["dung"], R["ex"][k]["tra_loi_duoc"]["dung"]) for k in RUNS}
    checks = [("ex", got, DEV_DOCS["ex"])]
    for code in ("A2", "A3"):
        checks.append(
            (
                f"group_{code}",
                {g: R["ex"][code]["theo_nhom"][g]["dung"] for g in GROUPS},
                DEV_DOCS[f"group_{code}"],
            )
        )
    rc = R["do_phu_truy_hoi_a3"]
    checks.append(
        (
            "recall",
            {"in_block": rc["trong_khoi"], "shown": rc["hien_ra"], "mentions": rc["cum"]},
            DEV_DOCS["recall"],
        )
    )
    checks.append(
        (
            "recall_shown_by_type",
            {k: [v["hien_ra"], v["cum"]] for k, v in rc["theo_loai"].items()},
            DEV_DOCS["recall_shown_by_type"],
        )
    )
    st = R["token_ten_chung"]
    checks.append(
        (
            "shared_tokens",
            {
                "mentions": st["cum"],
                "linker": st["lien_ket_dung"],
                "mặc định": st["mặc định"],
                "A2": st["A2"],
                "A3": st["A3"],
            },
            DEV_DOCS["shared_tokens"],
        )
    )
    cp = st["A3_chep_candidates"]
    checks.append(
        (
            "a3_copy_shared",
            {
                "copied": cp["chep"],
                "token_address": cp["co_dia_chi_token_dung"],
                "correct": cp["dung"],
            },
            DEV_DOCS["a3_copy_shared"],
        )
    )
    ca = R["a3_chep_candidates"]
    checks.append(
        (
            "a3_copy_all",
            {
                "copied": ca["chep"],
                "gold_address": ca["co_dia_chi_nhan_chuan"],
                "correct": ca["dung"],
            },
            DEV_DOCS["a3_copy_all"],
        )
    )
    checks.append(
        ("repair_skipped_A3", R["thoi_gian"]["A3"]["repair_skipped"], DEV_DOCS["repair_skipped_A3"])
    )
    bad = [(name, got, want) for name, got, want in checks if got != want]
    for name, got, want in bad:
        print(f"dev khác docs: {name}: {got}, docs {want}")
    if bad:
        raise SystemExit("số dev không khớp docs/baseline-no-linker.md")


def main() -> None:
    resources = load_resources(DB, KB_DIR)
    linker = EntityLinker(resources, class_rank="question")
    retriever = Retriever(resources)
    out = {}
    with SqlRunner(DB, timeout=30.0) as runner:
        for split in ("dev", "test"):
            out[split] = analyse(split, linker, runner, retriever)
    check_dev(out["dev"])
    out["cach_tinh"] = {
        "tap_chinh": "câu trả lời được (gold_sql khác rỗng)",
        "bo_15": list(CHANGED_AFTER_DEC_2),
        "kiem_dinh_chinh": "hoán vị đảo dấu chính xác theo template_id; Holm trên 4 phép chính",
        "phep_chinh": [f"{a} -> {b}" for a, b in PRIMARY],
        "tra_dia_chi": (
            "khop: một tập địa chỉ của câu SQL (truy vấn con chạy riêng, phép nối với bảng link.* "
            "dựng lại thành truy vấn riêng, hay danh sách viết sẵn) bằng đúng tập của nhãn chuẩn; "
            "giao: chỉ có tập giao khác rỗng; khong: không tập nào giao. khop nghĩa là câu SQL tra "
            "ra đúng tập, không có nghĩa là dùng nó đúng chỗ (không xét cột lọc); phép nối dựng "
            "lại bỏ điều kiện trên bảng chính, LIMIT và GROUP BY; truy vấn con tương quan không "
            "chạy riêng được nên tính là khong"
        ),
        "token_ten_chung": "cụm token của câu trả lời được, normalize_alias(text) ứng với >= 2 "
        "địa chỉ trong tokens_by_norm",
    }
    dump("duong_co_so.json", out)
    for split in ("dev", "test"):
        R = out[split]
        print(f"== {split}")
        for name, row in R["ex"].items():
            if isinstance(row, str):
                print(f"  {name:9} {row}")
                continue
            extra = (
                f", bỏ 15: {row['tra_loi_duoc_bo_15']['ex']}" if "tra_loi_duoc_bo_15" in row else ""
            )
            print(
                f"  {name:9} {row['tat_ca']['dung']}/{row['tat_ca']['n']} = {row['tat_ca']['ex']}; "
                f"trả lời được {row['tra_loi_duoc']['dung']}/{row['tra_loi_duoc']['n']} = "
                f"{row['tra_loi_duoc']['ex']}{extra}"
            )
        for label, comps in R["kiem_dinh"].items():
            for k, v in comps.items():
                holm_p = f" Holm {v['p_hoan_vi_holm']:.2g}" if "p_hoan_vi_holm" in v else ""
                print(
                    f"  [{label}] {k:16} ΔEX {v['delta_ex']:+.3f} câu {v['tot_len']}/{v['xau_di']} "
                    f"p {v['p_cau']:.2g} | mẫu {v['mau_tot_len']}/{v['mau_xau_di']} "
                    f"hoán vị {v['p_hoan_vi']:.2g}{holm_p} CI {v['ci95_delta_ex']}"
                )
    print("Đã ghi phan-tich/ket-qua/duong_co_so.json")


if __name__ == "__main__":
    main()
