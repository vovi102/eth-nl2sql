"""Hàm dùng chung cho các script phân tích Chương 5.

Mọi script chỉ ĐỌC trong eth-nl2sql/ và chỉ ghi vào thesis-report/phan-tich/ket-qua/.
Không đọc archive/.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]  # repo eth-nl2sql (thesis/thesis-report/phan-tich)
ROOT = REPO.parent
DATA = REPO / "data"
PRED = DATA / "predictions"
OUT = Path(__file__).resolve().parent / "ket-qua"

M3 = "qwen2.5-coder-3b-instruct-q4_k_m"
M15 = "qwen2.5-coder-1.5b-instruct-q4_k_m"
REJECTED_RULE = "phase1/dev-history/rejected-direction-rule"
F16 = "qwen2.5-coder-3b-instruct-fp16"

# Tên lần chạy -> phần đầu tên file trong data/predictions (thiếu .ex.json / .jsonl ...),
# theo bố cục
# thư mục con phase1/, phase2/ (README của data/predictions).
RUNS = {
    # giai đoạn 1, tập kiểm tra (S4)
    "t_p1_3b": f"phase1/test/test.predictions.prompts.{M3}",
    "t_p1_3b_nocheck": f"phase1/test/test.predictions.prompts.{M3}.no-check",
    "t_p1_3b_oracle": f"phase1/test/test.prompts.{M3}",
    "t_p1_3b_linked": f"phase1/test/test.predictions.prompts.linked-schema.{M3}",
    "t_p1_3b_noev": f"phase1/test/test.predictions.prompts.no-evidence.{M3}",
    "t_p1_3b_literal": f"phase1/test/test.predictions.prompts.literal.{M3}",
    "t_p1_15b": f"phase1/test/test.predictions.prompts.{M15}",
    # giai đoạn 2, tập kiểm tra (S8)
    "t_p2_3b": f"phase2/test/test.predictions.prompts.{M3}.3b-e2",
    "t_p2_3b_nocheck": f"phase2/test/test.predictions.prompts.{M3}.3b-e2.no-check",
    "t_p2_3b_oracle": f"phase2/test/test.prompts.{M3}.3b-e2",
    "t_p2_15b": f"phase2/test/test.predictions.prompts.{M15}.1.5b-e2",
    # giai đoạn 1, tập phát triển (bản đóng băng S0)
    "d_p1_3b": f"phase1/dev/dev.predictions.prompts.{M3}",
    "d_p1_3b_nocheck": f"phase1/dev/dev.predictions.prompts.{M3}.no-check",
    "d_p1_3b_oracle": f"phase1/dev/dev.prompts.{M3}",
    "d_p1_3b_linked": f"phase1/dev/dev.predictions.prompts.linked-schema.{M3}",
    "d_p1_3b_noev": f"phase1/dev/dev.predictions.prompts.no-evidence.{M3}",
    "d_p1_3b_literal": f"phase1/dev/dev.predictions.prompts.literal.{M3}",
    "d_p1_15b": f"phase1/dev/dev.predictions.prompts.{M15}",
    # giai đoạn 2, tập phát triển (S5, S6)
    "d_p2_15b_e1": f"phase2/dev/dev.predictions.prompts.{M15}.1.5b-e1",
    "d_p2_15b_e2": f"phase2/dev/dev.predictions.prompts.{M15}.1.5b-e2",
    "d_p2_15b_scale0": f"phase2/dev/dev.predictions.prompts.{M15}.1.5b-e2.scale0",
    "d_p2_3b_e1": f"phase2/dev/dev.predictions.prompts.{M3}.3b-e1",
    "d_p2_3b_e2": f"phase2/dev/dev.predictions.prompts.{M3}.3b-e2",
    "d_p2_3b_scale0": f"phase2/dev/dev.predictions.prompts.{M3}.3b-e2.scale0",
    # lượng tử hoá (S7): một lần thử, không kiểm tra ký hiệu giữ chỗ
    "q_q4_base": f"phase2/quant/dev.predictions.prompts.{M3}.no-check.no-repair",
    "q_q4_lora": f"phase2/quant/dev.predictions.prompts.{M3}.3b-e2.no-check.no-repair",
    "q_f16_base": f"phase2/quant/dev.predictions.prompts.{F16}.no-check.no-repair",
    "q_f16_lora": f"phase2/quant/dev.predictions.prompts.{F16}.3b-e2.no-check.no-repair",
    # các bước chọn cấu hình giai đoạn 1 trên tập phát triển
    "s1_first": f"phase1/dev-history/prompt-v1/dev.predictions.prompts.{M3}.no-check",
    "s2_check": f"phase1/dev-history/prompt-v1/dev.predictions.prompts.{M3}.placeholder-check",
    "s3_prefix": f"phase1/dev-history/before-hints/dev.predictions.prompts.{M3}",
    "s3_prefix_nocheck": f"phase1/dev-history/before-hints/dev.predictions.prompts.{M3}.no-check",
    "s4_rule_long": f"{REJECTED_RULE}/dev.predictions.prompts.{M3}.v2-long",
    "s4_rule_short": f"{REJECTED_RULE}/dev.predictions.prompts.{M3}.v3-short",
    "s5_hint1": f"phase1/dev-history/hint-v1/dev.predictions.prompts.{M3}",
    "s6_hint2": f"phase1/dev-history/before-tie-fix/dev.predictions.prompts.{M3}",
    "s6_hint2_oracle": f"phase1/dev-history/before-tie-fix/dev.prompts.{M3}",
    "s7_tiefix": f"phase1/dev/dev.predictions.prompts.{M3}",
    # chạy lại để kiểm tra tính tất định
    "recheck_p1": f"phase1/test/recheck/dev.predictions.prompts.{M3}",
    "recheck_p2": f"phase2/test/recheck/dev.predictions.prompts.{M3}.3b-e2",
}


def jload(path: Path):
    return json.loads(path.read_text())


def jlines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def ex_report(run: str) -> dict:
    return jload(PRED / f"{RUNS[run]}.ex.json")


def ex_details(run: str) -> dict[str, dict]:
    """question_id -> dòng chấm (kind, correct, ...)."""
    return {r["question_id"]: r for r in jlines(PRED / f"{RUNS[run]}.ex-details.jsonl")}


def correct(run: str) -> dict[str, bool]:
    return {q: r["correct"] for q, r in ex_details(run).items()}


def predictions(run: str) -> dict[str, dict]:
    return {r["question_id"]: r for r in jlines(PRED / f"{RUNS[run]}.jsonl")}


def meta(run: str) -> dict:
    return jload(PRED / f"{RUNS[run]}.jsonl.meta.json")


def gold(split: str) -> dict[str, dict]:
    return {r["question_id"]: r for r in jlines(DATA / "benchmark" / f"{split}.jsonl")}


def linking(split: str) -> dict[str, dict]:
    return {r["question_id"]: r for r in jlines(DATA / "linking" / f"{split}.predictions.jsonl")}


def binom_two_sided(b: int, c: int) -> float:
    """McNemar chính xác: kiểm định nhị thức hai phía trên các cặp bất đồng, p = 0,5.

    p = min(1, 2 * P(X <= min(b, c))) với X ~ Bin(b + c, 1/2); giống phase2_test.sh.
    """
    n, k = b + c, min(b, c)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2**n)


def mcnemar(a: dict[str, bool], b: dict[str, bool], ids=None) -> dict:
    """So lần chạy b với lần chạy a trên cùng tập câu: tốt lên (a sai, b đúng), xấu đi."""
    ids = sorted(set(a) & set(b) if ids is None else ids)
    better = sum(1 for q in ids if not a[q] and b[q])
    worse = sum(1 for q in ids if a[q] and not b[q])
    return {"better": better, "worse": worse, "n": len(ids),
            "a_correct": sum(a[q] for q in ids), "b_correct": sum(b[q] for q in ids),
            "p": binom_two_sided(better, worse)}


def fmt_p(p: float) -> str:
    if p < 1e-4:
        return "< 0,0001"
    return f"{p:.3f}".replace(".", ",")


ADDRESS_RE = re.compile(r"0x[0-9a-fA-F]{40}")
PLACEHOLDER_RE = re.compile(r"\{E\d+\}")


def near_templates(split: str) -> set[str]:
    """Mẫu của bộ đánh giá có ít nhất một mẫu huấn luyện gần (train/manifest.json, leakage.near)."""
    near = jload(DATA / "train" / "manifest.json")["leakage"]["near"]
    out = set()
    for rels in near.values():
        for rel in rels:
            sp, tpl, _kind = rel.split(":")
            if sp == split:
                out.add(tpl)
    return out


def _plain(obj):
    """Khoá tuple (Counter của bộ) thành chuỗi để ghi JSON."""
    if isinstance(obj, dict):
        return {(k if isinstance(k, (str, int, float, bool)) or k is None else str(k)): _plain(v)
                for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    return obj


def dump(name: str, obj) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(_plain(obj), indent=1, ensure_ascii=False, default=str) + "\n")
