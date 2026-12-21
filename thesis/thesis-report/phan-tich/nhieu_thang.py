"""Số liệu của phần dữ liệu hai tháng: mục 4.5 và mục 5.7 (CSDL hai tháng nạp lại 02/12/2026).

Chỉ ĐỌC trong repo eth-nl2sql, không chạy SQL, không mở DuckDB; ghi ket-qua/nhieu_thang.json
và in bảng. Không đọc archive/.

Chạy từ thư mục gốc eth-nl2sql/:  uv run python thesis/thesis-report/phan-tich/nhieu_thang.py
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]  # repo eth-nl2sql (thesis/thesis-report/phan-tich)
ROOT = REPO.parent
DATA = REPO / "data"
MULTI = DATA / "predictions/multi"


def span_order(m: tuple) -> tuple:
    """Thứ tự (cụm, loại, đích) theo vị trí cụm trong câu."""
    return (tuple(m[0]), m[1], str(m[2]))
OUT = Path(__file__).resolve().parent / "ket-qua" / "nhieu_thang.json"

M3, M15 = "qwen2.5-coder-3b-instruct-q4_k_m", "qwen2.5-coder-1.5b-instruct-q4_k_m"
RUNS = {"3b": M3, "3b_lora": f"{M3}.3b-e2", "1.5b": M15, "1.5b_lora": f"{M15}.1.5b-e2"}
SEPT_TEST = {
    "3b": DATA / f"predictions/phase1/test/test.predictions.prompts.{M3}.ex.json",
    "3b_lora": DATA / f"predictions/phase2/test/test.predictions.prompts.{M3}.3b-e2.ex.json",
    "1.5b": DATA / f"predictions/phase1/test/test.predictions.prompts.{M15}.ex.json",
    "1.5b_lora": DATA / f"predictions/phase2/test/test.predictions.prompts.{M15}.1.5b-e2.ex.json",
}
TABLES = ("blocks", "transactions", "token_transfers", "contracts", "tokens", "amended_tokens")
STRATA = ("september", "october", "across", "all_data")
# Bốn mẫu cần khung SQL mà dữ liệu huấn luyện không có (mục 5.5.3).
NO_FRAME = ("address_largest_eth_sent", "token_top_receivers", "token_largest_transfer",
            "class_top_contracts")  # fmt: skip


def load(path):
    return json.loads(Path(path).read_text())


def jsonl(path):
    return [json.loads(line) for line in open(path)]


def stratum(time):
    if time is None:
        return "all_data"
    start, end = time["start"][:10], time["end"][:10]
    return "september" if end <= "2026-10-01" else "october" if start >= "2026-10-01" else "across"


def gb(n):
    return round(n / 1e9, 1)


def extract(month):
    m = load(DATA / f"raw/{month}/manifest.json")
    rows = Counter()
    for name, job in m["jobs"].items():
        rows[name.split("/")[0]] += job["rows"]
    billed = sum(j["bytes_billed"] for j in m["jobs"].values())
    parity = sum(j.get("parity_bytes_billed", 0) for j in m["jobs"].values())
    files = sum(1 for line in open(DATA / f"raw/{month}/SHA256SUMS") if line.strip())
    return {"rows": {t: rows[t] for t in TABLES}, "total_rows": sum(rows[t] for t in TABLES),
            "files": files, "billed_gb": gb(billed), "parity_gb": gb(parity),
            "total_gb": gb(billed + parity), "completed_at": m["completed_at"]}  # fmt: skip


def database():
    two = load(DATA / "db/ethereum_2026-09_2026-10.report.json")
    sept = load(DATA / "db/ethereum.report.json")
    log = (DATA / "db/ethereum_2026-09_2026-10.build.log").read_text()
    elapsed = re.findall(r"elapsed (\d+):(\d+)", log)[-1]
    rows = {t: two["tables"][t]["rows"] for t in TABLES}
    return {
        "rows": rows, "total_rows": sum(rows.values()),
        "sept_rows": {t: sept["tables"][t]["rows"] for t in TABLES},
        "window": [two["window_start"], two["window_end_exclusive"]],
        "foreign_key_violations": two["foreign_key_violations"],
        "link": two["link"], "duckdb": two["duckdb_version"], "built_at": two["built_at"],
        "bytes": (DATA / "db/ethereum_2026-09_2026-10.duckdb").stat().st_size,
        "build_minutes": f"{elapsed[0]}:{elapsed[1]}",
        "sources": len(two["sources"]),
    }  # fmt: skip


def benchmark():
    man = load(DATA / "benchmark-multi/manifest.json")
    out = {"seed": man["seed"], "split_seed": man["split_seed"], "class_rank": man["class_rank"],
           "data_window": man["data_window"], "created": man["created"]}  # fmt: skip
    rejected = Counter()
    for t in man["templates"].values():
        rejected.update(t["rejected"])
    out["rejected"] = dict(rejected)
    out["rejected_total"] = sum(rejected.values())
    for split in ("dev", "test"):
        recs = jsonl(DATA / f"benchmark-multi/{split}.jsonl")
        out[split] = {
            "questions": len(recs),
            "templates": len({r["template_id"] for r in recs}),
            "lang": dict(Counter(r["lang"] for r in recs)),
            "with_sql": sum(r["gold_sql"] is not None for r in recs),
            "strata": dict(Counter(stratum(r["time"]) for r in recs if r["gold_sql"])),
            "first_id": recs[0]["question_id"],
        }
    out["strata_all"] = dict(sum((Counter(out[s]["strata"]) for s in ("dev", "test")), Counter()))
    # Thời gian câu hỏi theo tháng neo (mọi câu, kể cả câu NIL và không hỗ trợ).
    return out


def selfcheck():
    return {s: load(MULTI / f"selfcheck/{s}.ex.json")["overall"] for s in ("dev", "test")}


def linking():
    keys = ("mentions_strict", "entity_accuracy_at_1", "class_accuracy", "properties",
            "time_accuracy", "nil_accuracy")  # fmt: skip
    out = {}
    for name, d in (("multi", "linking-multi"), ("sept", "linking")):
        out[name] = {}
        for s in ("dev", "test"):
            r = load(DATA / f"{d}/{s}.report.json")
            out[name][s] = {k: {kk: (round(v, 3) if isinstance(v, float) else v)
                                for kk, v in r[k].items()} for k in keys}  # fmt: skip
    return out


def linking_errors():
    """Câu có cụm đề cập lệch nhãn chuẩn, chia theo ba dạng (đọc tay ở mục 5.7)."""
    out = {}
    for s in ("dev", "test"):
        gold = {r["question_id"]: r for r in jsonl(DATA / f"benchmark-multi/{s}.jsonl")}
        pred = {r["question_id"]: r for r in jsonl(DATA / f"linking-multi/{s}.predictions.jsonl")}
        rows = []
        for q, g in gold.items():
            key = lambda m: (tuple(m["span"]), m["type"], m.get("target"))  # noqa: E731
            gm, pm = {key(m) for m in g["mentions"]}, {key(m) for m in pred[q]["mentions"]}
            if gm == pm:
                continue
            text = g["question"]
            gold_only = [text[a:b] for (a, b), _, _ in sorted(gm - pm, key=span_order)]
            pred_only = [(text[a:b], t) for (a, b), t, _ in sorted(pm - gm, key=span_order)]
            if not gold_only and all(x == ("Rank", "nil") for x in pred_only):
                kind = "rank"
            elif {x for x, _ in pred_only} == set(gold_only):
                kind = "type"  # cùng cụm, khác loại đích
            else:
                kind = "long_name"  # tên chuẩn bị cắt thành nhiều cụm
            words = [len(re.findall(r"[^\W_]+", x)) for x in gold_only]
            rows.append({"id": q, "template": g["template_id"], "kind": kind,
                         "gold": gold_only, "pred": pred_only, "gold_words": words})
        out[s] = rows
    out["by_kind"] = dict(Counter(r["kind"] for s in ("dev", "test") for r in out[s]))
    return out


def runs():
    ana = load(MULTI / "multi.analysis.json")
    log = (MULTI / "multi.log").read_text()
    out = {"runtime_check": re.search(r"runtime check passed: (.*)", log).group(1),
           "minutes": int(re.search(r"done in (\d+) min", log).group(1))}  # fmt: skip
    ex = {}
    for name, run in RUNS.items():
        ex[name] = {s: load(MULTI / f"{s}.predictions.prompts.{run}.ex.json")["overall"]
                    for s in ("dev", "test")}  # fmt: skip
        ex[name]["sept_test"] = load(SEPT_TEST[name])["overall"]
        for s in ("dev", "test"):
            ex[name][f"{s}_strata"] = {k: ana[s][name][k] for k in STRATA}
            ex[name][f"{s}_near_far"] = {k: ana[s][name][k] for k in ("near", "far", "answerable")}
            ex[name][f"{s}_near_strata"] = {k: ana[s][name][f"near:{k}"] for k in STRATA}
    out["ex"] = ex
    out["mcnemar"] = {s: ana[s]["mcnemar"] for s in ("dev", "test")}

    # SQL và khoảng thời gian (M6): đếm theo cách dùng mốc ngày.
    tu = Counter()
    for s in ("dev", "test"):
        for name in RUNS:
            for st, cells in ana["time_use"][s][name].items():
                for k, n in cells.items():
                    tu[(name, k.split(":")[0])] += n
    out["time_use"] = {f"{n}:{u}": c for (n, u), c in sorted(tu.items())}

    # Theo mẫu, tập kiểm tra: tháng 9 so với hai tháng.
    tt = ana["test_templates"]
    diff = {n: max(abs(r[n][0] - r[n][1]) for r in tt.values()) for n in RUNS}
    changed = {n: {t: r[n] for t, r in tt.items() if r[n][0] != r[n][1]} for n in RUNS}
    out["templates"] = {"max_abs_diff": diff, "changed": changed,
                        "no_frame_lora": {t: (tt[t]["3b_lora"], tt[t]["1.5b_lora"])
                                          for t in NO_FRAME}}  # fmt: skip

    # Tầng "cả hai tháng" của tập kiểm tra: thành phần mẫu.
    gold = {r["question_id"]: r for r in jsonl(DATA / "benchmark-multi/test.jsonl")}
    held = load(DATA / "train/manifest.json")["leakage"]["held_out"]
    far = {t for t, b in held.items() if not b["near"]}
    ad = [r for r in gold.values() if r["gold_sql"] and r["time"] is None]
    across = [r for r in gold.values() if r["gold_sql"] and r["time"]
              and stratum(r["time"]) == "across"]  # fmt: skip
    ch = ana["all_data_changes_test"]
    out["all_data_test"] = {
        "questions": len(ad),
        "far": sum(r["template_id"] in far for r in ad),
        "no_frame": sum(r["template_id"] in NO_FRAME for r in ad),
        "no_frame_by_template": dict(Counter(r["template_id"] for r in ad
                                             if r["template_id"] in NO_FRAME)),
        "changes": ch,
        "worse_templates": {k: sorted({gold[q]["template_id"] for q in v["worse"]})
                            for k, v in ch.items()},
    }  # fmt: skip
    share = {}
    answerable = [r for r in gold.values() if r["gold_sql"]]
    for st in STRATA:
        rs = [r for r in answerable if stratum(r["time"]) == st]
        share[st] = [sum(r["template_id"] in far for r in rs), len(rs)]
    out["far_share_test"] = share | {"answerable": [sum(r["template_id"] in far
                                                        for r in answerable), len(answerable)]}
    # Câu vắt tháng mà 3B+LoRA sai (cả hai tập).
    wrong = []
    for s in ("dev", "test"):
        g = {r["question_id"]: r for r in jsonl(DATA / f"benchmark-multi/{s}.jsonl")}
        det = {d["question_id"]: d for d in jsonl(
            MULTI / f"{s}.predictions.prompts.{RUNS['3b_lora']}.ex-details.jsonl")}
        for q, r in g.items():
            if r["gold_sql"] and r["time"] and stratum(r["time"]) == "across" \
                    and not det[q]["correct"]:
                wrong.append([s, q, r["template_id"], det[q]["kind"]])
    out["across_wrong_3b_lora"] = wrong
    out["across_test"] = len(across)
    return out


def main():
    res = {"repo": str(REPO.relative_to(ROOT)), "oct": extract("2026-10"),
           "sept_extract": extract("2026-09"), "db": database(), "benchmark": benchmark(),
           "selfcheck": selfcheck(), "linking": linking(), "linking_errors": linking_errors(),
           "runs": runs()}  # fmt: skip
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
