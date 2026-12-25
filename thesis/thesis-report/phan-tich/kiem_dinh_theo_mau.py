"""Kiểm định theo mẫu câu hỏi (cụm) cho mọi so sánh có p của Chương 5 và mục 5.7.

McNemar coi các câu là độc lập, nhưng các câu của một mẫu (template_id) cùng khung SQL nên đúng
sai cùng nhau. Ở đây đơn vị là mẫu: d_k = số câu đúng của cấu hình sau trừ của cấu hình trước,
trên các câu của mẫu k trong tập so sánh. Với mỗi so sánh ghi:

- số theo câu (tốt lên, xấu đi, p McNemar chính xác), tự kiểm khớp số đã lưu trong
  ket-qua/ch5_so_lieu.json (đọc trước khi nạp ch5_so_lieu.py) hoặc ket-qua/nhieu_thang.json
  (n, hai số câu đúng, tốt lên, xấu đi, p);
- kiểm định CHÍNH: hoán vị đảo dấu chính xác theo mẫu. Dưới giả thuyết không, mỗi d_k mang dấu
  + hoặc - như nhau; p = P(|tổng| >= |tổng thật|), tính đúng trên cả 2^k cách đảo dấu (k mẫu có
  d_k khác 0), không lấy mẫu ngẫu nhiên. p nhỏ nhất đạt được là 2 / 2^k (`p_nho_nhat`);
- khoảng tin cậy 95% của chênh lệch EX bằng bootstrap lấy lại mẫu (10.000 lần, hạt giống 0,
  phân vị);
- phụ: kiểm định dấu hai phía trên các mẫu có d_k khác 0, và McNemar theo cụm của Durkalski và
  cộng sự (2003): chi2 = (tổng d_k)^2 / tổng d_k^2, một bậc tự do. Với khoảng 26 mẫu, phép xấp xỉ
  chi2 kém tin cậy; chỉ để đối chiếu.

Tập câu và dữ liệu lấy thẳng từ ch5_so_lieu.py (nạp như một module, in ra bị chặn), nên các
so sánh dùng đúng tập câu của Chương 5. Đường cơ sở không liên kết thực thể (A1, A2, A3) trên
tập kiểm tra hai tháng được thêm khi đã chạy (data/predictions/baseline/); chưa chạy thì ghi
"chua_chay".

Chỉ ĐỌC trong repo; ghi ket-qua/kiem_dinh_theo_mau.json. ch5_so_lieu.py khi nạp ghi lại
ket-qua/ch5_so_lieu.json và ket-qua/loss_curve.json; nếu một trong hai đổi nội dung, script trả
lại bản cũ và dừng. Bản so sánh là file trong cây làm việc, không phải bản đã commit: nếu
ch5_so_lieu.py đã được chạy riêng với dữ liệu sai thì phép tự kiểm không bắt được, khi đó chỉ
`git diff` trên ket-qua/ phát hiện. Không đọc archive/.
Chạy (từ thư mục repo): uv run python thesis/thesis-report/phan-tich/kiem_dinh_theo_mau.py
"""

from __future__ import annotations

import contextlib
import importlib
import io
import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from chung import DATA, OUT, PRED, binom_two_sided, dump, jlines, jload, mcnemar  # noqa: E402

BOOTSTRAP = 10_000
SEED = 0
M3, M15 = "qwen2.5-coder-3b-instruct-q4_k_m", "qwen2.5-coder-1.5b-instruct-q4_k_m"
MULTI = PRED / "multi"
BASELINE = PRED / "baseline"
BASELINE_TAGS = {"A1": "no-entities", "A2": "kb-tables", "A3": "retrieved"}
# 15 câu kiểm tra hai tháng có prompt mặc định đổi sau quy tắc ngày 2–3/12/2026 (gộp {E3}, bỏ {E}
# trần): lần chạy mặc định 0,771 đã lưu dùng prompt cũ của chúng. Lấy bằng cách so prompt dựng
# lại bằng mã hiện tại với data/prompts-multi/test.predictions.prompts.jsonl (20/12/2026).
CHANGED_AFTER_DEC_2 = (
    "m00314", "m00315", "m00316", "m00317", "m00318", "m00319", "m00320", "m00321", "m00322",
    "m00323", "m00324", "m00325", "m00385", "m00396", "m00397",
)  # fmt: skip


def exact_sign_flip(values: list[int]) -> float:
    """P(|tổng các ±v| >= |tổng thật|) khi mỗi dấu là ± với xác suất 1/2, tính đúng."""
    nonzero = [abs(v) for v in values if v]
    net = abs(sum(values))
    if not nonzero:
        return 1.0
    sums: Counter[int] = Counter({0: 1})
    for v in nonzero:
        nxt: Counter[int] = Counter()
        for s, n in sums.items():
            nxt[s + v] += n
            nxt[s - v] += n
        sums = nxt
    return sum(n for s, n in sums.items() if abs(s) >= net) / 2 ** len(nonzero)


def bootstrap_ci(per_template: dict[str, tuple[int, int]]) -> list[float]:
    """95% CI (phân vị) của chênh lệch EX, lấy lại mẫu có hoàn lại; per_template: (d_k, n_k)."""
    rng = random.Random(SEED)
    items = list(per_template.values())
    deltas = []
    for _ in range(BOOTSTRAP):
        pick = [items[rng.randrange(len(items))] for _ in items]
        deltas.append(sum(d for d, _ in pick) / sum(n for _, n in pick))
    deltas.sort()
    return [round(deltas[int(0.025 * BOOTSTRAP)], 4), round(deltas[int(0.975 * BOOTSTRAP) - 1], 4)]


def cluster(a: dict[str, bool], b: dict[str, bool], template_of: dict[str, str],
            ids=None) -> dict:  # fmt: skip
    """Số theo câu và theo mẫu của b so với a, trên `ids` (mặc định: các câu chung)."""
    ids = sorted(set(a) & set(b)) if ids is None else sorted(ids)
    per_question = mcnemar(a, b, ids)
    diff: dict[str, int] = defaultdict(int)
    size: Counter[str] = Counter()
    for q in ids:
        diff[template_of[q]] += int(b[q]) - int(a[q])
        size[template_of[q]] += 1
    values = list(diff.values())
    up, down = sum(v > 0 for v in values), sum(v < 0 for v in values)
    net, squares = sum(values), sum(v * v for v in values)
    chi2 = net * net / squares if squares else 0.0
    return {
        "n_cau": len(ids), "dung_truoc": per_question["a_correct"],
        "dung_sau": per_question["b_correct"], "tot_len": per_question["better"],
        "xau_di": per_question["worse"], "p_cau": per_question["p"],
        "delta_ex": round(net / len(ids), 4) if ids else 0.0,
        "n_mau": len(values), "mau_tot_len": up, "mau_xau_di": down,
        "mau_khong_doi": len(values) - up - down, "net": net,
        "p_hoan_vi": exact_sign_flip(values),
        "p_nho_nhat": 2 / 2 ** (up + down) if up + down else 1.0,
        "ci95_delta_ex": bootstrap_ci({t: (diff[t], size[t]) for t in diff}),
        "p_dau": binom_two_sided(up, down),
        "p_durkalski": math.erfc(math.sqrt(chi2 / 2)) if squares else 1.0,
    }  # fmt: skip


def check(
    name: str, got: dict, stored: dict, swap: bool = False, digits: int | None = None
) -> None:
    """Số theo câu phải trùng số đã lưu; swap: so sánh đã lưu theo chiều ngược lại; digits: p
    đã lưu được làm tròn."""
    better, worse = (
        (stored["worse"], stored["better"]) if swap else (stored["better"], stored["worse"])
    )
    want = {"tot_len": better, "xau_di": worse}
    if "n" in stored:
        a, b = (
            (stored["b_correct"], stored["a_correct"])
            if swap
            else (stored["a_correct"], stored["b_correct"])
        )
        want |= {"n_cau": stored["n"], "dung_truoc": a, "dung_sau": b}
    have = {k: got[k] for k in want}
    p = round(got["p_cau"], digits) if digits is not None else got["p_cau"]
    if have != want or p != stored["p"]:
        raise SystemExit(f"{name}: {have} p {p}, đã lưu {want} p {stored['p']}")


CH5_OUTPUTS = ("ch5_so_lieu.json", "loss_curve.json")  # các file ch5_so_lieu.py ghi khi nạp


def load_ch5():
    """Nạp ch5_so_lieu.py như một module (nó tính lại mọi số Chương 5), không in ra màn hình.

    Trả về (module, số đã lưu của ch5_so_lieu.json đọc TRƯỚC khi nạp). Khi nạp, ch5_so_lieu.py ghi
    lại các file trong CH5_OUTPUTS; nếu nội dung khác bản đã lưu thì cách tính hoặc dữ liệu đã đổi:
    trả lại bản đã lưu và dừng, để phép tự kiểm không so với chính file vừa sinh ra.
    """
    before = {n: (OUT / n).read_bytes() for n in CH5_OUTPUTS}
    changed: list[str] = []
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            c5 = importlib.import_module("ch5_so_lieu")
    finally:  # kể cả khi ch5_so_lieu.py dừng giữa chừng: trả lại mọi file đã bị ghi đè
        for n in CH5_OUTPUTS:
            if (OUT / n).read_bytes() != before[n]:
                changed.append(n)
                (OUT / n).write_bytes(before[n])
    if changed:
        raise SystemExit(f"ch5_so_lieu.py sinh ra {changed} khác bản đã lưu; đã trả lại bản cũ")
    return c5, json.loads(before["ch5_so_lieu.json"])


def multi_correct(split: str, tag: str, folder: Path = MULTI) -> dict[str, bool] | None:
    path = folder / f"{split}.predictions.prompts.{tag}.ex-details.jsonl"
    if not path.is_file():
        return None
    return {r["question_id"]: bool(r["correct"]) for r in jlines(path)}


def main() -> None:
    c5, stored = load_ch5()
    tpl = {s: {q: g["template_id"] for q, g in c5.G[s].items()} for s in ("dev", "test")}
    T, D, Q, S, RV = c5.T, c5.D, c5.Q, c5.SETS, stored["review"]
    abl, abd, p2, p2d = (stored[k] for k in ("ablation_test", "ablation_dev", "p2_test_mcnemar",
                                             "p2_dev_mcnemar"))  # fmt: skip
    near_held = [q for q in S["test"]["near"] if c5.EXPO["test"][q] == "held_out"]
    near_not = [q for q in S["test"]["near"] if c5.EXPO["test"][q] == "not_held_out"]

    # (tên, trước, sau, tập câu hoặc None, số đã lưu, đảo chiều)
    test_cases = [
        ("chép địa chỉ -> ký hiệu giữ chỗ (3B, GĐ1)", c5.c_lit, c5.c_def, c5.fit,
         stored["literal_test"]["mcnemar_default_to_literal"], True),
        ("bỏ kiểm tra -> có kiểm tra (3B, GĐ1)", T["nocheck"], T["3b"], None,
         abl["check: nocheck->default"], False),
        ("mặc định -> lược đồ rút gọn (3B, GĐ1)", T["3b"], T["linked"], None,
         abl["linked: default->linked"], False),
        ("mặc định -> liên kết chuẩn (3B, GĐ1)", T["3b"], T["oracle"], None,
         abl["oracle: default->oracle"], False),
        ("mặc định -> không khối gợi ý (3B, GĐ1)", T["3b"], T["noev"], None,
         abl["noev: default->noev"], False),
        ("3B -> 1,5B (GĐ1)", T["3b"], T["1.5b"], None, abl["1.5b: 3b->1.5b"], False),
        ("3B: GĐ1 -> GĐ2", T["3b"], T["p2_3b"], None, p2["3b: p1->p2"], False),
        ("3B bỏ kiểm tra: GĐ1 -> GĐ2", T["nocheck"], T["p2_nocheck"], None,
         p2["nocheck: p1->p2"], False),
        ("3B liên kết chuẩn: GĐ1 -> GĐ2", T["oracle"], T["p2_oracle"], None,
         p2["oracle: p1->p2"], False),
        ("1,5B: GĐ1 -> GĐ2", T["1.5b"], T["p2_1.5b"], None, p2["1.5b: p1->p2"], False),
        ("GĐ2: 1,5B -> 3B", T["p2_1.5b"], T["p2_3b"], None, p2["p2: 1.5b->3b"], False),
        ("3B GĐ1 -> 1,5B GĐ2", T["3b"], T["p2_1.5b"], None, p2["3b p1 -> 1.5b p2"], False),
        ("GĐ2: mặc định -> liên kết chuẩn", T["p2_3b"], T["p2_oracle"], None,
         p2["p2: default->oracle"], False),
        ("3B: GĐ1 -> GĐ2, mẫu gần", T["3b"], T["p2_3b"], S["test"]["near"],
         p2["p2 near: 3b p1->p2"], False),
        ("3B: GĐ1 -> GĐ2, mẫu xa", T["3b"], T["p2_3b"], S["test"]["far"],
         p2["p2 far: 3b p1->p2"], False),
        ("1,5B: GĐ1 -> GĐ2, mẫu gần", T["1.5b"], T["p2_1.5b"], S["test"]["near"],
         RV["1.5b_p1_p2_near_far"]["near"], False),
        ("1,5B: GĐ1 -> GĐ2, mẫu xa", T["1.5b"], T["p2_1.5b"], S["test"]["far"],
         RV["1.5b_p1_p2_near_far"]["far"], False),
        ("3B GĐ1 -> 1,5B GĐ2, mẫu gần", T["3b"], T["p2_1.5b"], S["test"]["near"],
         RV["3b_p1_vs_1.5b_p2_near_far"]["near"], False),
        ("3B GĐ1 -> 1,5B GĐ2, mẫu xa", T["3b"], T["p2_1.5b"], S["test"]["far"],
         RV["3b_p1_vs_1.5b_p2_near_far"]["far"], False),
        ("3B: GĐ1 -> GĐ2, mẫu gần, thực thể giữ riêng", T["3b"], T["p2_3b"], near_held,
         RV["held_out_near_mcnemar"]["held_out"], False),
        ("3B: GĐ1 -> GĐ2, mẫu gần, thực thể không giữ riêng", T["3b"], T["p2_3b"], near_not,
         RV["held_out_near_mcnemar"]["not_held_out"], False),
        ("mặc định -> liên kết chuẩn, câu lệch nghĩa (3B, GĐ1)", T["3b"], T["oracle"], c5.mis_ids,
         RV["sense_differ_mcnemar"]["p1 default->oracle"], False),
        ("3B: GĐ1 -> GĐ2, câu lệch nghĩa", T["3b"], T["p2_3b"], c5.mis_ids,
         RV["sense_differ_mcnemar"]["3b p1->p2"], False),
    ]  # fmt: skip
    if hasattr(c5, "side"):  # thước đo phụ: câu có thêm cột đúng số lượng của gold
        side = RV["side_measure_mcnemar"]
        test_cases += [
            ("thước đo phụ: 3B GĐ1 -> GĐ2", c5.side("t_p1_3b", "p1_3b"),
             c5.side("t_p2_3b", "p2_3b"), None, side["3b p1->p2"], False),
            ("thước đo phụ: liên kết chuẩn GĐ1 -> GĐ2", c5.side("t_p1_3b_oracle", "p1_oracle"),
             c5.side("t_p2_3b_oracle", "p2_oracle"), None, side["oracle p1->p2"], False),
            ("thước đo phụ: 3B GĐ1 -> 1,5B GĐ2", c5.side("t_p1_3b", "p1_3b"),
             c5.side("t_p2_15b", "p2_1.5b"), None, side["3b p1 -> 1.5b p2"], False),
            ("thước đo phụ: 1,5B GĐ1 -> GĐ2", c5.side("t_p1_15b", "p1_1.5b"),
             c5.side("t_p2_15b", "p2_1.5b"), None, side["1.5b p1->p2"], False),
        ]  # fmt: skip
    steps = stored["dev_steps_mcnemar"]
    dev_cases = [
        ("chép địa chỉ -> ký hiệu giữ chỗ (3B, GĐ1)", c5.c_litd, D["3b"], c5.fitd,
         stored["literal_dev"]["mcnemar_default_to_literal"], True),
        ("bỏ kiểm tra -> có kiểm tra (3B, GĐ1)", D["nocheck"], D["3b"], None,
         abd["check: nocheck->default"], False),
        ("mặc định -> lược đồ rút gọn (3B, GĐ1)", D["3b"], D["linked"], None,
         abd["linked: default->linked"], False),
        ("mặc định -> liên kết chuẩn (3B, GĐ1)", D["3b"], D["oracle"], None,
         abd["oracle: default->oracle"], False),
        ("mặc định -> không khối gợi ý (3B, GĐ1)", D["3b"], D["noev"], None,
         abd["noev: default->noev"], False),
        ("1,5B: GĐ1 -> e2", D["1.5b"], D["p2_1.5b"], None, p2d["1.5b: p1->e2"], False),
        ("1,5B: GĐ1 -> e1", D["1.5b"], D["p2_1.5b_e1"], None, p2d["1.5b: p1->e1"], False),
        ("1,5B: e1 -> e2", D["p2_1.5b_e1"], D["p2_1.5b"], None, p2d["1.5b: e1->e2"], False),
        ("3B: GĐ1 -> e2", D["3b"], D["p2_3b"], None, p2d["3b: p1->e2"], False),
        ("3B: GĐ1 -> e1", D["3b"], D["p2_3b_e1"], None, p2d["3b: p1->e1"], False),
        ("3B: e1 -> e2", D["p2_3b_e1"], D["p2_3b"], None, p2d["3b: e1->e2"], False),
        ("GĐ2 e2: 1,5B -> 3B", D["p2_1.5b"], D["p2_3b"], None, p2d["1.5b e2 -> 3b e2"], False),
        ("3B GĐ1 -> 1,5B e2", D["3b"], D["p2_1.5b"], None, p2d["3b p1 -> 1.5b e2"], False),
        ("bước 2: kiểm tra ký hiệu giữ chỗ", c5.correct("s1_first"), c5.correct("s2_check"),
         None, steps["s2_vs_s1"], False),
        ("bước 5: gợi ý thuộc tính 1", c5.correct("s3_prefix"), c5.correct("s5_hint1"), None,
         steps["s5_vs_s3"], False),
        ("bước 6: gợi ý thuộc tính 2", c5.correct("s5_hint1"), c5.correct("s6_hint2"), None,
         steps["s6_vs_s5"], False),
        ("quy tắc chiều, bản dài (bị loại)", c5.correct("s3_prefix"), c5.correct("s4_rule_long"),
         None, steps["rule_long_vs_s3"], False),
        ("quy tắc chiều, bản ngắn (bị loại)", c5.correct("s3_prefix"),
         c5.correct("s4_rule_short"), None, steps["rule_short_vs_s3"], False),
        ("lượng tử: fp16 so với Q4, không LoRA", Q["q_q4_base"], Q["q_f16_base"], None,
         stored["quant"]["base fp16 vs q4"], False),
        ("lượng tử: fp16 so với Q4, có LoRA", Q["q_q4_lora"], Q["q_f16_lora"], None,
         stored["quant"]["lora fp16 vs q4"], False),
        ("LoRA ở Q4", Q["q_q4_base"], Q["q_q4_lora"], None, stored["quant"]["lora at q4"], False),
        ("LoRA ở fp16", Q["q_f16_base"], Q["q_f16_lora"], None, stored["quant"]["lora at fp16"],
         False),
    ]  # fmt: skip

    R: dict[str, dict] = {"thang_9_test": {}, "thang_9_dev": {}, "hai_thang_test": {},
                          "hai_thang_dev": {}, "duong_co_so": {}}  # fmt: skip
    for part, cases, split in (("thang_9_test", test_cases, "test"),
                               ("thang_9_dev", dev_cases, "dev")):  # fmt: skip
        for name, a, b, ids, saved, swap in cases:
            got = cluster(a, b, tpl[split], ids)
            check(f"{part}: {name}", got, saved, swap)
            R[part][name] = got

    two = jload(OUT / "nhieu_thang.json")["runs"]["mcnemar"]
    tags = {"3b": M3, "3b_lora": f"{M3}.3b-e2", "1.5b": M15, "1.5b_lora": f"{M15}.1.5b-e2"}
    for split in ("test", "dev"):
        mtpl = {r["question_id"]: r["template_id"]
                for r in jlines(DATA / "benchmark-multi" / f"{split}.jsonl")}  # fmt: skip
        M = {k: multi_correct(split, v) for k, v in tags.items()}
        for name, a, b, key in [
            ("3B: GĐ1 -> GĐ2", "3b", "3b_lora", "3b_lora_vs_3b"),
            ("1,5B: GĐ1 -> GĐ2", "1.5b", "1.5b_lora", "1.5b_lora_vs_1.5b"),
            ("GĐ2: 1,5B -> 3B", "1.5b_lora", "3b_lora", "3b_lora_vs_1.5b_lora"),
        ]:
            got = cluster(M[a], M[b], mtpl)
            check(f"hai tháng {split}: {name}", got, two[split][key]["all"], digits=4)
            R[f"hai_thang_{split}"][name] = got
        if split == "dev":
            continue
        # Tính thêm ngày 25/12/2026, sau khi đã xem kết quả: bỏ 15 câu có {E} trần trong prompt cũ,
        # và tách mẫu gần, mẫu xa (chỉ các câu trả lời được).
        near = set(jload(MULTI / "multi.analysis.json")["near_templates"])
        far = set(jload(MULTI / "multi.analysis.json")["far_templates"])
        subsets = {
            "bỏ 15 câu đã đổi": [q for q in mtpl if q not in CHANGED_AFTER_DEC_2],
            "mẫu gần": [q for q, t in mtpl.items() if t in near],
            "mẫu xa": [q for q, t in mtpl.items() if t in far],
        }
        for label, ids in subsets.items():
            for name, a, b in (("3B: GĐ1 -> GĐ2", "3b", "3b_lora"),
                               ("1,5B: GĐ1 -> GĐ2", "1.5b", "1.5b_lora")):  # fmt: skip
                R["hai_thang_test"][f"{name}, {label}"] = cluster(M[a], M[b], mtpl, ids)

    # Đường cơ sở: 296 câu trả lời được của tập kiểm tra hai tháng, và bản bỏ 15 câu đã đổi.
    gold = {r["question_id"]: r for r in jlines(DATA / "benchmark-multi" / "test.jsonl")}
    mtpl = {q: r["template_id"] for q, r in gold.items()}
    answerable = sorted(q for q, r in gold.items() if r["gold_sql"])
    unchanged = [q for q in answerable if q not in CHANGED_AFTER_DEC_2]
    runs = {"mặc định": multi_correct("test", M3)}
    runs |= {
        code: multi_correct("test", f"{tag}.{M3}", BASELINE) for code, tag in BASELINE_TAGS.items()
    }
    R["duong_co_so"]["chua_chay"] = [k for k, v in runs.items() if v is None]
    for before, after in (("mặc định", "A1"), ("mặc định", "A2"), ("mặc định", "A3"),
                          ("A1", "A2"), ("A2", "A3")):  # fmt: skip
        if runs[before] is None or runs[after] is None:
            continue
        for label, ids in ((f"{len(answerable)} câu", answerable),
                           (f"{len(unchanged)} câu, bỏ 15 câu đã đổi", unchanged)):  # fmt: skip
            got = cluster(runs[before], runs[after], mtpl, ids)
            R["duong_co_so"][f"{before} -> {after} (3B, {label})"] = got

    R["cach_tinh"] = {"don_vi": "template_id", "kiem_dinh_chinh": "hoán vị đảo dấu chính xác",
                      "bootstrap": BOOTSTRAP, "hat_giong": SEED}  # fmt: skip
    dump("kiem_dinh_theo_mau.json", R)
    for part in ("thang_9_test", "thang_9_dev", "hai_thang_test", "hai_thang_dev", "duong_co_so"):
        for name, v in R[part].items():
            if not isinstance(v, dict):
                print(f"{part:14} {name}: {v}")
                continue
            print(f"{part:14} {name:52} câu {v['tot_len']:>2}/{v['xau_di']:<3} "
                  f"p {v['p_cau']:.2g} | "
                  f"mẫu {v['mau_tot_len']:>2}/{v['mau_xau_di']:<2} hoán vị {v['p_hoan_vi']:.2g} "
                  f"(>= {v['p_nho_nhat']:.2g}) CI {v['ci95_delta_ex']}")  # fmt: skip
    print("Đã ghi phan-tich/ket-qua/kiem_dinh_theo_mau.json")


if __name__ == "__main__":
    main()
