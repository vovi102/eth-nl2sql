"""Số bổ sung trên dữ liệu nhiều tháng cho báo cáo tóm tắt (tính ngày 25/12/2026).

Không gọi mô hình sinh SQL: chỉ đọc dự đoán đã lưu ở data/predictions/multi/ và chạy lại SQL trên
DuckDB (chỉ đọc). Các phép tính này làm sau khi đã xem kết quả tập kiểm tra.

- kiem_tra_ky_hieu: 3B gốc, tập kiểm tra, không có và có bước kiểm tra ký hiệu giữ chỗ. Khi tắt bước
  này, câu nào ở lần sinh đầu chạy được nhưng bỏ sót ký hiệu (`missing_placeholder`) thì giữ
  luôn SQL đó; mọi câu khác không đổi, vì giải mã tham lam. Cách dựng lại được kiểm trên lần chạy
  `--no-placeholder-check` thật ở data/predictions/phase1/test: SQL cuối phải trùng ở mọi câu.
  SQL cuối của các câu liên quan cũng được chấm lại và phải trùng điểm đã lưu.
- thuc_the_giu_rieng: mẫu gần, chia theo `train_exposure`, hàm của evaluate-sql.
- cau_sai: các câu trả lời được mà mô hình sai, trong đó bao nhiêu câu bộ liên kết đọc đúng mọi đích
  (loại, đích, N của lớp) và khoảng thời gian so với nhãn chuẩn.
- cau_vi_du: SQL 3B gốc sinh cho câu m00011 và kết quả chạy.
- so_lieu_csdl: token mang symbol USDT, và năm DEX lớn nhất theo lượt gọi trên toàn bộ dữ liệu.
- do_dai_prompt (chỉ tính lại khi có --tokens): token của prompt mặc định và prompt chép địa chỉ; cần một
  llama-server (chỉ dùng bộ tách token) và các prompt dựng bằng `build-prompts --literal`. Không có
  --tokens thì giữ mục đã lưu. Prompt mặc định là bản đã dùng khi chạy (11/2026), prompt chép địa
  chỉ dựng ngày 25/12/2026 bằng mã khi đó, nên 15 câu đã đổi gợi ý khác nhau vài dòng.

Chạy từ thư mục gốc eth-nl2sql/ (khoảng 4 phút); ghi ket-qua/nhieu_thang_bo_sung.json:
  uv run python thesis/thesis-report/phan-tich/nhieu_thang_bo_sung.py [--tokens FILE]
FILE là báo cáo của `eth-nl2sql count-prompt-tokens --report`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import duckdb

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from chung import DATA, M3, M15, OUT, PRED, REPO, dump, jlines, jload  # noqa: E402
from kiem_dinh_theo_mau import cluster  # noqa: E402

from eth_nl2sql import paths  # noqa: E402
from eth_nl2sql.linking.linker import EntityLinker  # noqa: E402
from eth_nl2sql.linking.resources import load_resources  # noqa: E402
from eth_nl2sql.sql.evaluation import held_out_targets, run_questions, train_exposure  # noqa: E402
from eth_nl2sql.sql.execution import SqlRunner  # noqa: E402

DB = DATA / "db" / "ethereum_2026-09_2026-10.duckdb"
MULTI = PRED / "multi"
EXAMPLE = "m00011"
MEMORY = "3GB"


def by_id(path: Path) -> dict[str, dict]:
    return {r["question_id"]: r for r in jlines(path)}


def correct(tag: str) -> dict[str, bool]:
    path = MULTI / f"test.predictions.prompts.{tag}.ex-details.jsonl"
    return {q: r["correct"] for q, r in by_id(path).items()}


def names_and_time(record: dict) -> tuple:
    targets = sorted(
        (m["type"], str(m.get("target")), str(m.get("top_n"))) for m in record["mentions"]
    )
    time = record["time"]
    return targets, time and (time["start"], time["end"])


def missed_first(record: dict) -> bool:
    """Lần sinh đầu chạy được nhưng bỏ sót ký hiệu, nên bước kiểm tra đã hỏi lại."""
    tries = record.get("attempts", [])
    return len(tries) == 2 and tries[0]["error_kind"] == "missing_placeholder"


def without_check(record: dict) -> str | None:
    return record["attempts"][0]["sql"] if missed_first(record) else record["sql"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tokens", type=Path, help="báo cáo của count-prompt-tokens")
    args = parser.parse_args()
    R: dict = {}

    # Cách dựng lại phải cho đúng SQL của lần chạy --no-placeholder-check thật.
    base = PRED / "phase1" / "test" / f"test.predictions.prompts.{M3}"
    real = by_id(base.with_name(base.name + ".no-check.jsonl"))
    checked = by_id(base.with_name(base.name + ".jsonl"))
    differ = [q for q, r in checked.items() if without_check(r) != real[q]["sql"]]
    if differ or set(real) != set(checked):
        raise SystemExit(f"cách dựng lại không trùng lần chạy thật ở {differ}")

    gold = by_id(DATA / "benchmark-multi" / "test.jsonl")
    template = {q: g["template_id"] for q, g in gold.items()}
    linking = jlines(DATA / "linking-multi" / "test.predictions.jsonl")
    preds = by_id(MULTI / f"test.predictions.prompts.{M3}.jsonl")
    linker = EntityLinker(load_resources(DB, paths.KNOWLEDGE_BASE_DIR, memory_limit=MEMORY))
    stored = correct(M3)
    asked = [q for q, r in preds.items() if missed_first(r)]
    questions = [gold[q] for q in asked]
    with SqlRunner(DB, timeout=30, memory_limit=MEMORY) as runner:
        def rescore(sql_of) -> dict[str, bool]:
            rows = [{"question_id": q, "decision": "sql", "sql": sql_of(preds[q])} for q in asked]
            scored = run_questions(questions, rows, linking, linker, runner, linked=True)
            return {r["question_id"]: r["correct"] for r in scored}

        final = rescore(lambda r: r["sql"])
        if final != {q: stored[q] for q in asked}:
            raise SystemExit("SQL cuối chấm lại khác điểm đã lưu")
        first = rescore(without_check)

        dev = by_id(DATA / "benchmark-multi" / "dev.jsonl")[EXAMPLE]
        sql = by_id(MULTI / f"dev.predictions.prompts.{M3}.jsonl")[EXAMPLE]["sql"]
        addresses = linker.placeholder_addresses(dev)
    R["kiem_tra_ky_hieu"] = {
        "hoi_lai_vi_bo_sot": len(asked),
        **cluster(stored | first, stored, template),
    }

    held = held_out_targets(jload(DATA / "train" / "manifest.json"))
    exposure = {
        q: train_exposure(
            g, held, lambda c, n, g=g: linker.class_members(c, n, linker.rank_window(g))
        )
        for q, g in gold.items()
    }
    near = set(jload(MULTI / "multi.analysis.json")["near_templates"])
    R["thuc_the_giu_rieng"] = {}
    for name, a, b in (("3B", M3, f"{M3}.3b-e2"), ("1,5B", M15, f"{M15}.1.5b-e2")):
        before, after = correct(a), correct(b)
        for label in ("held_out", "not_held_out"):
            ids = [q for q in gold if template[q] in near and exposure[q] == label]
            R["thuc_the_giu_rieng"][f"{name}, mẫu gần, {label}"] = cluster(
                before, after, template, ids
            )

    read = {r["question_id"]: names_and_time(r) for r in linking}
    R["cau_sai"] = {}
    for name, tag in (("3B", M3), ("3B + LoRA", f"{M3}.3b-e2")):
        wrong = [q for q, ok in correct(tag).items() if gold[q]["gold_sql"] and not ok]
        right = sum(read[q] == names_and_time(gold[q]) for q in wrong)
        R["cau_sai"][name] = {"sai": len(wrong), "dung_ten_va_thoi_gian": right}

    config = {"memory_limit": MEMORY, "TimeZone": "UTC"}
    with duckdb.connect(str(DB), read_only=True, config=config) as con:
        filled = sql.replace("{E1}", "(" + ", ".join(f"'{a}'" for a in addresses["E1"]) + ")")
        R["cau_vi_du"] = {
            "question_id": EXAMPLE, "question": dev["question"], "sql": sql,
            "so_dia_chi": len(addresses["E1"]), "ket_qua": con.execute(filled).fetchall(),
        }  # fmt: skip
        callers = con.execute(
            "SELECT to_address, count(DISTINCT from_address) AS n FROM transactions WHERE "
            "to_address IN (SELECT address FROM tokens WHERE symbol = 'USDT') GROUP BY 1 "
            "ORDER BY n DESC LIMIT 2"
        ).fetchall()
        same_symbol = con.execute("SELECT count(*) FROM tokens WHERE symbol = 'USDT'").fetchone()
    dex = linker.class_members("dex", 5)
    R["so_lieu_csdl"] = {
        "token_symbol_usdt": same_symbol[0], "usdt_vi_goi_hai_token_dau": callers,
        "top5_dex": {e: len(a) for e, a in dex},
        "top5_dex_dia_chi": len({x for _, a in dex for x in a}),
    }  # fmt: skip
    if args.tokens:
        report = jload(args.tokens)
        R["do_dai_prompt"] = {
            "n_ctx": report["n_ctx"],
            "files": {Path(name).name: v for name, v in report["files"].items()},
        }
    elif (saved := OUT / "nhieu_thang_bo_sung.json").is_file():
        if "do_dai_prompt" in (old := jload(saved)):
            R["do_dai_prompt"] = old["do_dai_prompt"]
    dump("nhieu_thang_bo_sung.json", R)
    print(json.dumps(R, indent=1, ensure_ascii=False, default=str))
    print(f"Đã ghi {REPO.name}/thesis/thesis-report/phan-tich/ket-qua/nhieu_thang_bo_sung.json")


if __name__ == "__main__":
    main()
