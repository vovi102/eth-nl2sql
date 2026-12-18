"""Các số của Chương 5 phải chạy lại SQL: đo phụ ở hai mẫu "lớn nhất" và tự kiểm bộ chấm.

Chạy (môi trường của eth-nl2sql, không ghi gì vào eth-nl2sql/):
    cd eth-nl2sql && PYTHONDONTWRITEBYTECODE=1 .venv/bin/python \
        ../thesis-report/phan-tich/ch5_db.py [--skip-self-check]
Ghi: thesis-report/phan-tich/ket-qua/ch5_db.json

DuckDB mở ở chế độ chỉ đọc với TimeZone='UTC' (SqlRunner, load_resources của eth-nl2sql đều đặt
read_only=True và TimeZone UTC; script kiểm lại cả hai). Đây là đo phụ: số chính thức vẫn là EX
trong các file *.ex.json.
"""

from __future__ import annotations

import argparse
import sys
import time

sys.dont_write_bytecode = True
from chung import DATA, REPO, correct, dump, gold, linking, predictions  # noqa: E402

sys.path.insert(0, str(REPO / "src"))
from eth_nl2sql.entity_linking import EntityLinker  # noqa: E402
from eth_nl2sql.entity_linking_resources import load_resources  # noqa: E402
from eth_nl2sql.execution_evaluation import (  # noqa: E402
    gold_as_predictions, run_questions, same_rows,
)
from eth_nl2sql.sql_execution import SqlRunner  # noqa: E402

DB = DATA / "db" / "ethereum.duckdb"
KB = DATA / "entity_knowledge_base"
LARGEST = ("address_largest_eth_sent", "token_largest_transfer")


def amount_only(question: str) -> bool:
    """Câu chỉ hỏi số lượng (không hỏi giao dịch nào / lượt nào)."""
    q = question.strip()
    return q.startswith("What was the largest") or "bao nhiêu lượng" in q


def has_gold_amount(gold_run, pred_run) -> bool:
    """Kết quả dự đoán có một cột bằng cột số lượng (cột cuối) của SQL chuẩn, cùng số dòng."""
    if not (gold_run.ok and pred_run.ok) or pred_run.truncated:
        return False
    if len(gold_run.rows) != len(pred_run.rows):
        return False
    amount = [(row[-1],) for row in gold_run.rows]
    for j in range(len(pred_run.columns)):
        if same_rows(amount, [(row[j],) for row in pred_run.rows]):
            return True
    return False


def side_measure(runner, linker, G, LK) -> dict:
    runs = {"p1_3b": ("t_p1_3b", False), "p1_oracle": ("t_p1_3b_oracle", True),
            "p1_linked": ("t_p1_3b_linked", False), "p1_1.5b": ("t_p1_15b", False),
            "p2_3b": ("t_p2_3b", False), "p2_oracle": ("t_p2_3b_oracle", True),
            "p2_1.5b": ("t_p2_15b", False)}
    ids = sorted(q for q, g in G.items() if g["template_id"] in LARGEST)
    only = [q for q in ids if amount_only(G[q]["question"])]
    gold_runs = {q: runner.run(G[q]["gold_sql"], linker.placeholder_addresses(G[q])) for q in ids}
    assert all(r.ok for r in gold_runs.values())
    out = {"questions": len(ids), "amount_only": only, "amount_only_n": len(only), "runs": {}}
    for name, (run, oracle) in runs.items():
        P, C = predictions(run), correct(run)
        extra = []
        for q in only:
            if C[q]:
                continue
            p = P[q]
            if p["decision"] != "sql" or "skipped" in p:
                continue
            record = G[q] if oracle else LK[q]
            pr = runner.run(p.get("sql"), linker.placeholder_addresses(record))
            if has_gold_amount(gold_runs[q], pr):
                extra.append(q)
        ok_official = sum(C.values())
        out["runs"][name] = {"official": [ok_official, len(C)],
                             "amount_only_correct_official": sum(C[q] for q in only),
                             "extra_with_gold_amount": extra,
                             "side_ex": [ok_official + len(extra), len(C)],
                             "side_ex_value": round((ok_official + len(extra)) / len(C), 4),
                             "amount_only_with_amount": sum(C[q] for q in only) + len(extra)}
    return out


def transformations(runner, linker, G) -> dict:
    """Biến đổi SQL chuẩn rồi chấm lại bằng chính hàm so kết quả của evaluate-sql.

    (a) bọc trong truy vấn ngoài, đảo thứ tự và đổi tên mọi cột: giữ nghĩa, phải được chấm đúng;
    (b) đổi hệ số chia 1e18 thành 1e17: đổi nghĩa, phải bị chấm sai.
    """
    from eth_nl2sql.execution_evaluation import results_match

    res = {"reorder_rename": [0, 0], "divisor_1e17": [0, 0], "divisor_same_result": []}
    for q, g in sorted(G.items()):
        if not g["gold_sql"]:
            continue
        addr = linker.placeholder_addresses(g)
        base = runner.run(g["gold_sql"], addr)
        cols = list(reversed(base.columns))
        outer = ", ".join(f'"{c}" AS c{i}' for i, c in enumerate(cols))
        wrapped = f"SELECT {outer} FROM ({g['gold_sql']}) AS t"
        r = runner.run(wrapped, addr)
        res["reorder_rename"][1] += 1
        res["reorder_rename"][0] += results_match(base, r)
        if "1e18" in g["gold_sql"]:
            r = runner.run(g["gold_sql"].replace("1e18", "1e17"), addr)
            res["divisor_1e17"][1] += 1
            caught = not results_match(base, r)
            res["divisor_1e17"][0] += caught
            if not caught:
                res["divisor_same_result"].append(q)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-self-check", action="store_true")
    args = ap.parse_args()
    t0 = time.time()
    linker = EntityLinker(load_resources(DB, KB))
    out = {"db": str(DB)}
    with SqlRunner(DB, timeout=30.0, memory_limit="4GB") as runner:
        tz = runner.con.execute("SELECT current_setting('TimeZone')").fetchone()[0]
        ro = runner.con.execute("SELECT current_setting('access_mode')").fetchone()[0]
        out["timezone"], out["access_mode"] = tz, ro
        assert tz == "UTC", tz
        G = gold("test")
        out["largest_side_measure"] = side_measure(runner, linker, G, linking("test"))
        print("đo phụ:", out["largest_side_measure"]["runs"])
        if not args.skip_self_check:
            for split in ("dev", "test"):
                g = list(gold(split).values())
                res = run_questions(g, gold_as_predictions(g), g, linker, runner)
                out[f"self_check_{split}"] = [sum(r["correct"] for r in res), len(res)]
                print("tự kiểm", split, out[f"self_check_{split}"])
            out["transform_dev"] = transformations(runner, linker, gold("dev"))
            print("biến đổi (dev):", out["transform_dev"])
    out["seconds"] = round(time.time() - t0, 1)
    dump("ch5_db.json", out)
    print("Đã ghi phan-tich/ket-qua/ch5_db.json", out["timezone"], out["access_mode"], out["seconds"], "s")


if __name__ == "__main__":
    main()
