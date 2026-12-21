"""Tính lại mọi con số của Chương 5 không cần chạy SQL, từ file kết quả của eth-nl2sql.

Chạy từ thư mục gốc eth-nl2sql/:  uv run python thesis/thesis-report/phan-tich/ch5_so_lieu.py
Ghi:   thesis/thesis-report/phan-tich/ket-qua/ch5_so_lieu.json (và in báo cáo ra màn hình).
Chỉ đọc eth-nl2sql/data/ và eth-nl2sql/models/lora/*/run.json. Không đọc archive/.
"""

from __future__ import annotations

import re
import statistics
from pathlib import Path
import sys
from collections import Counter, defaultdict

sys.dont_write_bytecode = True
from chung import (  # noqa: E402
    ADDRESS_RE, DATA, PLACEHOLDER_RE, PRED, REPO, RUNS, binom_two_sided, correct, dump,
    ex_details, ex_report, fmt_p, gold, jlines, jload, linking, mcnemar, meta,
    near_templates, predictions,
)

R: dict = {}


def show(title: str, obj) -> None:
    print(f"\n== {title}")
    if isinstance(obj, dict):
        for k, v in obj.items():
            print(f"  {k}: {v}")
    else:
        print(f"  {obj}")


# ---------------------------------------------------------------- tập câu, mẫu gần/xa
G = {"dev": gold("dev"), "test": gold("test")}
BM = jload(DATA / "benchmark" / "manifest.json")
TM = jload(DATA / "train" / "manifest.json")


def answerable(split: str) -> list[str]:
    return sorted(q for q, g in G[split].items() if g["gold_sql"])


NEAR = {s: near_templates(s) for s in ("dev", "test")}
SETS: dict[str, dict[str, list[str]]] = {}
for s in ("dev", "test"):
    ans = answerable(s)
    near = [q for q in ans if G[s][q]["template_id"] in NEAR[s]]
    far = [q for q in ans if G[s][q]["template_id"] not in NEAR[s]]
    SETS[s] = {"answerable": ans, "near": near, "far": far}
R["near_far_sets"] = {
    s: {"answerable": len(v["answerable"]), "near_q": len(v["near"]), "far_q": len(v["far"]),
        "near_templates": sorted({G[s][q]["template_id"] for q in v["near"]}),
        "far_templates": sorted({G[s][q]["template_id"] for q in v["far"]})}
    for s, v in SETS.items()
}
show("mẫu gần/xa", {s: (v["answerable"], v["near_q"], v["far_q"], len(v["near_templates"]),
                     len(v["far_templates"])) for s, v in R["near_far_sets"].items()})


# ---------------------------------------------------------------- thực thể giữ riêng (R8)
def held_out_label(g: dict) -> str:
    """Như execution_evaluation.train_exposure; lớp tính qua top_n thành viên đầu theo thứ
    hạng trong benchmark/manifest.json -> class_members (cùng thứ tự với class_members)."""
    removed = TM["holdout"]["removed"]
    held = {"entity": set(TM["holdout_entities"]), "address": set(removed["addresses"]),
            "token": set(removed["tokens"])}
    named = [m for m in g["mentions"] if m["type"] in ("entity", "address", "token", "class")]
    if not named:
        return "no_named_target"
    for m in named:
        if m["type"] == "class":
            members = {e for e, _ in BM["class_members"][m["target"]][: m["top_n"]]}
            if members & held["entity"]:
                return "held_out"
        elif m["target"] in held[m["type"]]:
            return "held_out"
    return "not_held_out"


EXPO = {s: {q: held_out_label(g) for q, g in G[s].items()} for s in G}
R["exposure_counts"] = {s: dict(Counter(EXPO[s].values())) for s in EXPO}
show("thực thể giữ riêng (đếm câu)", R["exposure_counts"])


def split_counts(run: str, split: str) -> dict:
    c = correct(run)
    out = {}
    for name, ids in SETS[split].items():
        out[name] = [sum(c[q] for q in ids), len(ids)]
    for lab in ("held_out", "not_held_out", "no_named_target"):
        ids = [q for q in G[split] if EXPO[split][q] == lab]
        out[lab] = [sum(c[q] for q in ids), len(ids)]
        idsn = [q for q in SETS[split]["near"] if EXPO[split][q] == lab]
        out[f"near_{lab}"] = [sum(c[q] for q in idsn), len(idsn)]
    for lang in ("vi", "en"):
        ids = [q for q in G[split] if G[split][q]["lang"] == lang]
        out[lang] = [sum(c[q] for q in ids), len(ids)]
    out["all"] = [sum(c.values()), len(c)]
    return out


def per_template(run: str, split: str) -> dict[str, list[int]]:
    c = correct(run)
    out: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for q, g in G[split].items():
        out[g["template_id"]][0] += c[q]
        out[g["template_id"]][1] += 1
    return dict(out)


# ---------------------------------------------------------------- 5.3 liên kết
def link_table(split: str) -> dict:
    rep = jload(DATA / "linking" / f"{split}.report.json")
    m, p = rep["mentions_strict"], rep["properties"]
    acc = lambda k: [rep[k]["hits"], rep[k]["total"], round(rep[k]["accuracy"], 4)]  # noqa: E731
    return {
        "questions": rep["questions"],
        "mention_P_R_F1": [round(m["precision"], 4), round(m["recall"], 4), round(m["f1"], 4)],
        "mention_tp_pred_gold": [m["tp"], m["pred"], m["gold"]],
        "acc_at_1": acc("entity_accuracy_at_1"),
        "recall_at_5": acc("entity_recall_at_5"),
        "nil": acc("nil_accuracy"), "nil_reason": acc("nil_reason_accuracy"),
        "class": acc("class_accuracy"), "time": acc("time_accuracy"),
        "unsupported": acc("unsupported_accuracy"),
        "property_P_R_F1": [round(p["precision"], 4), round(p["recall"], 4), round(p["f1"], 4)],
        "property_tp_pred_gold": [p["tp"], p["pred"], p["gold"]],
        "acc1_by_type": {t: [v["hits"], v["total"]]
                         for t, v in rep["entity_accuracy_at_1_by_type"].items()},
    }


R["linking"] = {s: link_table(s) for s in ("dev", "test")}
show("liên kết", R["linking"])


def mention_key(m: dict) -> tuple:
    return (tuple(m["span"]), m["type"], m.get("target"))


def linking_errors(split: str) -> dict:
    lk = linking(split)
    fp, fn, wrong_target, nil_rank = [], [], [], []
    sense_mismatch = []
    for q, g in G[split].items():
        p = lk[q]
        gk = {mention_key(m) for m in g["mentions"]}
        pk = {mention_key(m) for m in p["mentions"]}
        gspan = {tuple(m["span"]): m for m in g["mentions"]}
        for m in p["mentions"]:
            if mention_key(m) in gk:
                continue
            gm = gspan.get(tuple(m["span"]))
            if gm is not None and gm["type"] == m["type"]:
                wrong_target.append((q, g["template_id"], m["text"], gm.get("target"), m.get("target")))
            elif gm is None:
                fp.append((q, g["template_id"], m["text"], m["type"], m.get("reason")))
                if m["type"] == "nil" and m["text"] == "Rank":
                    nil_rank.append(q)
            else:
                fp.append((q, g["template_id"], m["text"], m["type"], "type/span khác"))
        for m in g["mentions"]:
            if mention_key(m) not in pk and tuple(m["span"]) not in {tuple(x["span"]) for x in p["mentions"]}:
                fn.append((q, g["template_id"], m["text"], m["type"]))
        if g["gold_sql"]:
            gs = sorted(x["sense_id"] for x in g["properties"])
            ps = sorted(x["sense_id"] for x in p["properties"])
            if gs != ps:
                sense_mismatch.append((q, g["template_id"], sorted(set(gs) - set(ps)), sorted(set(ps) - set(gs))))
    tpl = Counter(t for _, t, *_ in sense_mismatch)
    failed = [x for x in sense_mismatch if x[1] == "entity_failed_calls"]
    largest = [x for x in sense_mismatch if x[1] == "token_largest_transfer"]
    return {
        "false_positive_mentions": fp, "missed_mentions": fn, "wrong_target": wrong_target,
        "nil_rank_questions": nil_rank,
        "nil_rank_answerable": [q for q in nil_rank if G[split][q]["gold_sql"]],
        "sense_mismatch_questions": len(sense_mismatch),
        "sense_mismatch_detail": [(q, t, G[split][q]["question"], miss, extra) for q, t, miss, extra in sense_mismatch],
        "sense_mismatch_by_template": dict(tpl.most_common()),
        "entity_failed_calls_missing": [(q, miss, extra) for q, _, miss, extra in failed],
        "token_largest_transfer_extra": Counter(tuple(e) for *_, e in largest),
        "sense_match_ids": sorted(set(answerable(split)) - {q for q, *_ in sense_mismatch}),
    }


LE = {s: linking_errors(s) for s in ("dev", "test")}
for s in LE:
    show(f"lỗi liên kết {s}", {k: v for k, v in LE[s].items() if k != "sense_match_ids"})
R["linking_errors"] = {s: {k: v for k, v in LE[s].items() if k != "sense_match_ids"} for s in LE}

# ---------------------------------------------------------------- 5.4.1 các bước trên dev
steps = ["s1_first", "s2_check", "s3_prefix", "s4_rule_long", "s4_rule_short", "s5_hint1",
         "s6_hint2", "s7_tiefix"]
R["dev_steps"] = {}
for s in steps:
    o = ex_report(s)["overall"]
    g = meta(s)["generation"]
    fa = meta(s).get("summary", {}).get("first_attempt", {})
    R["dev_steps"][s] = {"correct": o["correct"], "n": o["questions"], "ex": round(o["ex"], 3),
                         "placeholder_check": g.get("placeholder_check"),
                         "fixed_prefix_tokens": g.get("fixed_prefix_tokens"),
                         "first_missing_placeholder": fa.get("missing_placeholder"),
                         "started": meta(s).get("started")}
show("các bước chọn cấu hình (dev)", R["dev_steps"])

# số câu mẫu entity_top_callers / address_token_received / entity_distinct_callers qua các bước
watch = ["entity_top_callers", "address_token_received", "entity_distinct_callers"]
R["dev_steps_templates"] = {s: {t: per_template(s, "dev")[t] for t in watch} for s in steps}
show("mẫu theo dõi qua các bước", R["dev_steps_templates"])

# câu tự viết địa chỉ / thiếu ký hiệu giữ chỗ ở lần thử đầu: bước 3 so với quy tắc from/to
R["dev_steps_mcnemar"] = {
    "s2_vs_s1": mcnemar(correct("s1_first"), correct("s2_check")),
    "s5_vs_s3": mcnemar(correct("s3_prefix"), correct("s5_hint1")),
    "s6_vs_s5": mcnemar(correct("s5_hint1"), correct("s6_hint2")),
    "rule_long_vs_s3": mcnemar(correct("s3_prefix"), correct("s4_rule_long")),
    "rule_short_vs_s3": mcnemar(correct("s3_prefix"), correct("s4_rule_short")),
}
show("McNemar các bước dev", R["dev_steps_mcnemar"])


# ---------------------------------------------------------------- tính tất định
def first_replies(run: str) -> dict[str, str | None]:
    return {q: (p["attempts"][0]["reply"] if p.get("attempts") else None)
            for q, p in predictions(run).items()}


def all_replies(run: str) -> dict[str, tuple]:
    return {q: (p["decision"], tuple(a["reply"] for a in p.get("attempts", [])))
            for q, p in predictions(run).items()}


def same(a: dict, b: dict) -> list[int]:
    keys = sorted(set(a) & set(b))
    return [sum(a[k] == b[k] for k in keys), len(keys)]


asked = lambda run: {q for q, p in predictions(run).items() if p.get("attempts")}  # noqa: E731
fv1a, fv1b = first_replies("s1_first"), first_replies("s2_check")
ids = sorted(asked("s1_first") & asked("s2_check"))
R["determinism"] = {
    "prompt_v1_first_attempt_same_nocheck_vs_check": [sum(fv1a[q] == fv1b[q] for q in ids), len(ids)],
    "fixed_prefix_first_attempt_same_nocheck_vs_check": (lambda a, b, i: [sum(a[q] == b[q] for q in i), len(i)])(
        first_replies("s3_prefix"), first_replies("s3_prefix_nocheck"),
        sorted(asked("s3_prefix") & asked("s3_prefix_nocheck"))),
    "recheck_S4_vs_frozen_all_replies": same(all_replies("recheck_p1"), all_replies("d_p1_3b")),
    "recheck_S8_vs_S6_all_replies": same(all_replies("recheck_p2"), all_replies("d_p2_3b_e2")),
    "scale0_3b_vs_phase1": same(all_replies("d_p2_3b_scale0"), all_replies("d_p1_3b")),
    "scale0_15b_vs_phase1": same(all_replies("d_p2_15b_scale0"), all_replies("d_p1_15b")),
    "quant_q4base_first_vs_p1_nocheck_first": same(first_replies("q_q4_base"), first_replies("d_p1_3b_nocheck")),
    "quant_q4lora_vs_S6": same(
        {q: v[1][:1] for q, v in all_replies("q_q4_lora").items()},
        {q: v[1][:1] for q, v in all_replies("d_p2_3b_e2").items()}),
}
show("tính tất định", R["determinism"])


# giữa hai lần chạy khác file prompt: câu có prompt giống hệt có cho câu trả lời đầu giống nhau?
def cross_run(ra: str, rb: str, fa: str, fb: str) -> dict:
    PA = {r["question_id"]: r for r in jlines(DATA / "prompts" / fa)}
    PB = {r["question_id"]: r for r in jlines(DATA / "prompts" / fb)}
    pa, pb, ca, cb = predictions(ra), predictions(rb), correct(ra), correct(rb)
    both = [q for q in pa if pa[q].get("attempts") and pb[q].get("attempts")]
    same_p = [q for q in both if PA[q]["messages"] == PB[q]["messages"]]
    diff_p = [q for q in both if PA[q]["messages"] != PB[q]["messages"]]
    fr = lambda p, q: p[q]["attempts"][0]["reply"]  # noqa: E731
    return {"same_prompt": len(same_p), "same_prompt_reply_differs": sum(fr(pa, q) != fr(pb, q) for q in same_p),
            "same_prompt_result_changes": sum(ca[q] != cb[q] for q in same_p),
            "diff_prompt": len(diff_p), "diff_prompt_reply_differs": sum(fr(pa, q) != fr(pb, q) for q in diff_p),
            "diff_prompt_result_changes": sum(ca[q] != cb[q] for q in diff_p),
            "result_changes_total": sum(ca[q] != cb[q] for q in ca),
            "started": [meta(ra).get("started"), meta(rb).get("started")],
            "prefix_tokens": [meta(ra)["generation"].get("fixed_prefix_tokens"),
                              meta(rb)["generation"].get("fixed_prefix_tokens")]}


R["cross_run"] = {
    "dev default vs oracle": cross_run("d_p1_3b", "d_p1_3b_oracle", "dev.predictions.prompts.jsonl", "dev.prompts.jsonl"),
    "test p1 default vs oracle": cross_run("t_p1_3b", "t_p1_3b_oracle", "test.predictions.prompts.jsonl", "test.prompts.jsonl"),
    "test p2 default vs oracle": cross_run("t_p2_3b", "t_p2_3b_oracle", "test.predictions.prompts.jsonl", "test.prompts.jsonl"),
}
# lần chạy đứng ngay trước lần chạy liên kết chuẩn trên dev (cùng mô hình 3B, theo giờ bắt đầu)
dev_runs = sorted((meta(k).get("started"), k, meta(k)["generation"].get("fixed_prefix_tokens"))
                  for k in ("d_p1_3b", "d_p1_3b_nocheck", "d_p1_3b_linked", "d_p1_3b_noev", "d_p1_3b_literal",
                            "d_p1_3b_oracle"))
test_runs = sorted((meta(k).get("started"), k, meta(k)["generation"].get("fixed_prefix_tokens"))
                   for k in ("t_p1_3b", "t_p1_3b_nocheck", "t_p1_3b_oracle", "t_p1_3b_linked", "t_p1_3b_noev",
                             "t_p1_3b_literal"))
R["run_order"] = {"dev_3b": dev_runs, "test_3b": test_runs}
show("giữa hai lần chạy (prompt giống hệt)", R["cross_run"])
show("thứ tự các lần chạy 3B", R["run_order"])

# ---------------------------------------------------------------- 5.4.2 giai đoạn 1 trên test
cfg_p1 = [("3b", "t_p1_3b", "d_p1_3b"), ("nocheck", "t_p1_3b_nocheck", "d_p1_3b_nocheck"),
          ("linked", "t_p1_3b_linked", "d_p1_3b_linked"), ("oracle", "t_p1_3b_oracle", "d_p1_3b_oracle"),
          ("noev", "t_p1_3b_noev", "d_p1_3b_noev"), ("literal", "t_p1_3b_literal", "d_p1_3b_literal"),
          ("1.5b", "t_p1_15b", "d_p1_15b")]


def run_row(run: str) -> dict:
    rep, mt = ex_report(run), meta(run)
    sm = mt["summary"]
    o, a = rep["overall"], rep["answerable"]
    return {"correct": o["correct"], "n": o["questions"], "ex": round(o["ex"], 3),
            "ans": [a["correct"], a["questions"], round(a["ex"], 3)],
            "sec_per_sql": round(sm["seconds_per_question"], 2),
            "asked": sm["asked"], "skipped": sm["skipped"],
            "repaired": sm["repaired"], "repair_ran": sm["repair_ran"],
            "kinds": rep["kinds"], "first_attempt": sm.get("first_attempt"),
            "wall_seconds": mt.get("wall_seconds")}


R["p1_test"] = {}
for name, t, d in cfg_p1:
    R["p1_test"][name] = {"test": run_row(t), "dev": run_row(d)}
show("giai đoạn 1 (test, dev)", {k: (v["test"]["correct"], v["test"]["ex"], v["test"]["ans"],
                                   v["test"]["sec_per_sql"], v["test"]["repaired"], v["test"]["repair_ran"],
                                   v["dev"]["correct"], v["dev"]["n"], v["dev"]["ex"])
                               for k, v in R["p1_test"].items()})

# literal: chỉ các câu vừa ngữ cảnh
lit = predictions("t_p1_3b_literal")
skipped = sorted(q for q, p in lit.items() if "skipped" in p)
fit = sorted(q for q in G["test"] if q not in skipped)
c_lit = {q: r["correct"] for q, r in ex_details("t_p1_3b_literal").items()}
c_def = correct("t_p1_3b")
fit_ans = [q for q in fit if G["test"][q]["gold_sql"]]
R["literal_test"] = {
    "skipped": len(skipped),
    "skipped_by_group": dict(Counter(BM["templates"][G["test"][q]["template_id"]]["group"] for q in skipped)),
    "fit": len(fit), "fit_answerable": len(fit_ans),
    "literal_correct_fit": sum(c_lit[q] for q in fit), "default_correct_fit": sum(c_def[q] for q in fit),
    "literal_correct_fit_ans": sum(c_lit[q] for q in fit_ans), "default_correct_fit_ans": sum(c_def[q] for q in fit_ans),
    "mcnemar_default_to_literal": mcnemar(c_def, c_lit, fit),
    "literal_kinds": dict(Counter(ex_details("t_p1_3b_literal")[q]["kind"] for q in fit)),
}
lit_d = predictions("d_p1_3b_literal")
skd = sorted(q for q, p in lit_d.items() if "skipped" in p)
fitd = sorted(q for q in G["dev"] if q not in skd)
c_litd = {q: r["correct"] for q, r in ex_details("d_p1_3b_literal").items()}
R["literal_dev"] = {"skipped": len(skd), "fit": len(fitd),
                    "literal_correct_fit": sum(c_litd[q] for q in fitd),
                    "default_correct_fit": sum(correct("d_p1_3b")[q] for q in fitd),
                    "mcnemar_default_to_literal": mcnemar(correct("d_p1_3b"), c_litd, fitd)}
show("literal", {"test": R["literal_test"], "dev": R["literal_dev"]})

# phần chia theo nhóm, ngôn ngữ, phân biệt được
R["p1_groups"] = {}
for name, run in [("3b", "t_p1_3b"), ("oracle", "t_p1_3b_oracle"), ("linked", "t_p1_3b_linked"),
                  ("1.5b", "t_p1_15b")]:
    rep = ex_report(run)
    R["p1_groups"][name] = {
        **{f"group:{g}": [v["correct"], v["questions"]] for g, v in rep["by_group"].items()},
        **{f"lang:{g}": [v["correct"], v["questions"]] for g, v in rep["by_lang"].items()},
        **{f"disc:{g}": [v["correct"], v["questions"]] for g, v in rep["discriminating"].items()},
        **{f"phen:{g}": [v["correct"], v["questions"]] for g, v in rep["by_phenomenon"].items()},
    }
show("giai đoạn 1 theo phần (test)", R["p1_groups"])

# ---------------------------------------------------------------- 5.4.3 thí nghiệm bỏ thành phần
T = {k: correct(v) for k, v in [("3b", "t_p1_3b"), ("nocheck", "t_p1_3b_nocheck"),
                                 ("oracle", "t_p1_3b_oracle"), ("linked", "t_p1_3b_linked"),
                                 ("noev", "t_p1_3b_noev"), ("1.5b", "t_p1_15b"),
                                 ("p2_3b", "t_p2_3b"), ("p2_nocheck", "t_p2_3b_nocheck"),
                                 ("p2_oracle", "t_p2_3b_oracle"), ("p2_1.5b", "t_p2_15b")]}
D = {k: correct(v) for k, v in [("3b", "d_p1_3b"), ("nocheck", "d_p1_3b_nocheck"),
                                 ("oracle", "d_p1_3b_oracle"), ("linked", "d_p1_3b_linked"),
                                 ("noev", "d_p1_3b_noev"), ("1.5b", "d_p1_15b"),
                                 ("p2_3b_e1", "d_p2_3b_e1"), ("p2_3b", "d_p2_3b_e2"),
                                 ("p2_1.5b_e1", "d_p2_15b_e1"), ("p2_1.5b", "d_p2_15b_e2")]}
R["ablation_test"] = {
    "check: nocheck->default": mcnemar(T["nocheck"], T["3b"]),
    "linked: default->linked": mcnemar(T["3b"], T["linked"]),
    "oracle: default->oracle": mcnemar(T["3b"], T["oracle"]),
    "noev: default->noev": mcnemar(T["3b"], T["noev"]),
    "1.5b: 3b->1.5b": mcnemar(T["3b"], T["1.5b"]),
}
R["ablation_dev"] = {
    "check: nocheck->default": mcnemar(D["nocheck"], D["3b"]),
    "linked: default->linked": mcnemar(D["3b"], D["linked"]),
    "oracle: default->oracle": mcnemar(D["3b"], D["oracle"]),
    "noev: default->noev": mcnemar(D["3b"], D["noev"]),
}
show("bỏ thành phần (test)", R["ablation_test"])
show("bỏ thành phần (dev)", R["ablation_dev"])

# no-evidence: câu đúng là câu nào
ne = ex_details("t_p1_3b_noev")
R["noev_test"] = {"correct_by_expected": dict(Counter(r["expected"] for r in ne.values() if r["correct"])),
                  "unanswerable_wrong": sum(1 for r in ne.values() if r["expected"] != "sql" and not r["correct"]),
                  "kinds": dict(Counter(r["kind"] for r in ne.values()))}
show("không khối gợi ý (test)", R["noev_test"])


# lần thử đầu bỏ sót ký hiệu giữ chỗ (3B mặc định, test): viết địa chỉ nào?
def missing_first(run: str, prompts_file: str) -> dict:
    P = predictions(run)
    PT_ = {r["question_id"]: r for r in jlines(DATA / "prompts" / prompts_file)}
    any_sql = next(q for q, r in PT_.items() if r.get("messages"))
    schema = PT_[any_sql]["messages"][1]["content"].split("### Evidence")[0]
    examples = {a.lower() for a in ADDRESS_RE.findall(schema)}
    out = Counter()
    for p in P.values():
        a = (p.get("attempts") or [None])[0]
        if not a or a["error_kind"] != "missing_placeholder":
            continue
        lits = [x.lower() for x in ADDRESS_RE.findall(a["sql"] or "")]
        out["n"] += 1
        out["literal_address"] += bool(lits)
        out["literal_is_schema_example"] += any(x in examples for x in lits)
        out["name_or_symbol_filter"] += bool(re.search(r"\b(name|symbol)\s*(=|IN|LIKE|ILIKE)", a["sql"] or "", re.I))
    return dict(out) | {"schema_example_addresses": len(examples)}


R["missing_first_attempt"] = {"t_p1_3b": missing_first("t_p1_3b", "test.predictions.prompts.jsonl")}
show("lần thử đầu bỏ sót ký hiệu giữ chỗ", R["missing_first_attempt"])

# oracle - pipeline: 9 câu oracle đúng mà mặc định sai
ora_better = sorted(q for q in T["3b"] if not T["3b"][q] and T["oracle"][q])
ora_worse = sorted(q for q in T["3b"] if T["3b"][q] and not T["oracle"][q])
match_ids = set(LE["test"]["sense_match_ids"])
lk_t = linking("test")
R["oracle_gap"] = {
    "better": [(q, G["test"][q]["template_id"], G["test"][q]["lang"],
                "sense_match" if q in match_ids else "sense_differs",
                [m["text"] for m in lk_t[q]["mentions"] if m["type"] == "nil"]) for q in ora_better],
    "worse": [(q, G["test"][q]["template_id"]) for q in ora_worse],
}
show("oracle - pipeline", R["oracle_gap"])

# chia theo nghĩa khớp / lệch gold
mis_ids = sorted(set(answerable("test")) - match_ids)
R["sense_split_test"] = {
    name: {"match": [sum(T[name][q] for q in match_ids), len(match_ids)],
           "differ": [sum(T[name][q] for q in mis_ids), len(mis_ids)]}
    for name in ("3b", "oracle", "1.5b", "p2_3b", "p2_oracle", "p2_1.5b")
}
show("nghĩa của bộ liên kết khớp / lệch gold", R["sense_split_test"])

# linked schema: các câu tốt lên theo mẫu; lỗi contracts.name
lk_better = sorted(q for q in T["3b"] if not T["3b"][q] and T["linked"][q])
P1 = predictions("t_p1_3b")
name_sub = re.compile(r"FROM\s+contracts\s+WHERE\s+name\s*=", re.I)
R["linked_schema"] = {
    "better_by_template": dict(Counter(G["test"][q]["template_id"] for q in lk_better)),
    "contracts_name_default": {
        t: sum(1 for q, g in G["test"].items() if g["template_id"] == t and P1[q].get("sql")
               and name_sub.search(P1[q]["sql"]))
        for t in ("address_eth_received",)},
    "contracts_name_default_all": sum(1 for q in G["test"] if P1[q].get("sql") and name_sub.search(P1[q]["sql"])),
    "contracts_name_oracle_all": sum(1 for q, p in predictions("t_p1_3b_oracle").items()
                                     if p.get("sql") and name_sub.search(p["sql"])),
    "contracts_name_repeat": sum(1 for q, p in P1.items() if len(p.get("attempts", [])) == 2
                                 and p["attempts"][0]["sql"] and name_sub.search(p["attempts"][0]["sql"])
                                 and p["attempts"][0]["sql"] == p["attempts"][1]["sql"]),
}
show("lược đồ rút gọn", R["linked_schema"])

# ---------------------------------------------------------------- mẫu theo từng cấu hình (test)
TPL = {name: per_template(run, "test") for name, run in [
    ("p1_3b", "t_p1_3b"), ("p1_oracle", "t_p1_3b_oracle"), ("p1_linked", "t_p1_3b_linked"),
    ("p1_1.5b", "t_p1_15b"), ("p2_3b", "t_p2_3b"), ("p2_oracle", "t_p2_3b_oracle"),
    ("p2_1.5b", "t_p2_15b")]}
R["templates_test"] = {t: {k: TPL[k][t] for k in TPL} | {"near": t in NEAR["test"],
                                                         "group": BM["templates"][t]["group"]}
                       for t in sorted(TPL["p1_3b"])}
show("theo mẫu (test)", {t: (v["near"], v["p1_3b"], v["p2_3b"], v["p1_1.5b"], v["p2_1.5b"],
                             v["p1_oracle"], v["p2_oracle"]) for t, v in R["templates_test"].items()})
TPLD = {name: per_template(run, "dev") for name, run in [
    ("p1_3b", "d_p1_3b"), ("p1_1.5b", "d_p1_15b"), ("p2_3b", "d_p2_3b_e2"), ("p2_1.5b", "d_p2_15b_e2"),
    ("q4_base", "q_q4_base"), ("f16_base", "q_f16_base"), ("q4_lora", "q_q4_lora"), ("f16_lora", "q_f16_lora")]}
R["templates_dev"] = {t: {k: TPLD[k][t] for k in TPLD} | {"near": t in NEAR["dev"]}
                      for t in sorted(TPLD["p1_3b"])}
show("theo mẫu (dev)", {t: (v["near"], v["p1_3b"], v["p2_3b"], v["p1_1.5b"], v["p2_1.5b"])
                        for t, v in R["templates_dev"].items()})

# ---------------------------------------------------------------- gần/xa, giữ riêng
R["splits"] = {name: split_counts(run, sp) for name, run, sp in [
    ("t_p1_3b", "t_p1_3b", "test"), ("t_p1_oracle", "t_p1_3b_oracle", "test"),
    ("t_p1_linked", "t_p1_3b_linked", "test"), ("t_p1_nocheck", "t_p1_3b_nocheck", "test"),
    ("t_p1_1.5b", "t_p1_15b", "test"),
    ("t_p2_3b", "t_p2_3b", "test"), ("t_p2_oracle", "t_p2_3b_oracle", "test"),
    ("t_p2_nocheck", "t_p2_3b_nocheck", "test"), ("t_p2_1.5b", "t_p2_15b", "test"),
    ("d_p1_3b", "d_p1_3b", "dev"), ("d_p1_1.5b", "d_p1_15b", "dev"),
    ("d_p2_3b_e1", "d_p2_3b_e1", "dev"), ("d_p2_3b_e2", "d_p2_3b_e2", "dev"),
    ("d_p2_1.5b_e1", "d_p2_15b_e1", "dev"), ("d_p2_1.5b_e2", "d_p2_15b_e2", "dev"),
    ("q_q4_base", "q_q4_base", "dev"), ("q_q4_lora", "q_q4_lora", "dev"),
    ("q_f16_base", "q_f16_base", "dev"), ("q_f16_lora", "q_f16_lora", "dev")]}
show("gần / xa / giữ riêng / ngôn ngữ", R["splits"])

# ---------------------------------------------------------------- 5.5 giai đoạn 2
R["p2_dev_rows"] = {k: run_row(v) for k, v in [
    ("1.5b_p1", "d_p1_15b"), ("1.5b_e1", "d_p2_15b_e1"), ("1.5b_e2", "d_p2_15b_e2"),
    ("3b_p1", "d_p1_3b"), ("3b_e1", "d_p2_3b_e1"), ("3b_e2", "d_p2_3b_e2")]}
show("giai đoạn 2 dev", {k: (v["correct"], v["ex"], v["ans"], v["sec_per_sql"], v["repaired"],
                            v["repair_ran"], (v["first_attempt"] or {}).get("missing_placeholder"))
                        for k, v in R["p2_dev_rows"].items()})
R["p2_dev_mcnemar"] = {
    "1.5b: p1->e2": mcnemar(D["1.5b"], D["p2_1.5b"]),
    "1.5b: p1->e1": mcnemar(D["1.5b"], D["p2_1.5b_e1"]),
    "1.5b: e1->e2": mcnemar(D["p2_1.5b_e1"], D["p2_1.5b"]),
    "3b: p1->e2": mcnemar(D["3b"], D["p2_3b"]),
    "3b: p1->e1": mcnemar(D["3b"], D["p2_3b_e1"]),
    "3b: e1->e2": mcnemar(D["p2_3b_e1"], D["p2_3b"]),
    "1.5b e2 -> 3b e2": mcnemar(D["p2_1.5b"], D["p2_3b"]),
    "3b p1 -> 1.5b e2": mcnemar(D["3b"], D["p2_1.5b"]),
}
show("McNemar dev giai đoạn 2", R["p2_dev_mcnemar"])
R["p2_dev_wrong"] = {
    k: [(q, G["dev"][q]["template_id"], G["dev"][q]["lang"], ex_details(v)[q]["kind"])
        for q, ok in correct(v).items() if not ok]
    for k, v in [("3b_e2", "d_p2_3b_e2"), ("1.5b_e2", "d_p2_15b_e2")]}
show("câu dev còn sai ở giai đoạn 2", R["p2_dev_wrong"])
# hai điểm lưu khác nhau ở câu nào
for m, e1, e2 in [("1.5b", "d_p2_15b_e1", "d_p2_15b_e2"), ("3b", "d_p2_3b_e1", "d_p2_3b_e2")]:
    a, b = predictions(e1), predictions(e2)
    R.setdefault("p2_dev_e1_e2_sql_differs", {})[m] = sorted(q for q in a if a[q].get("sql") != b[q].get("sql"))
show("e1 khác e2 (SQL)", R["p2_dev_e1_e2_sql_differs"])

R["p2_test_rows"] = {k: run_row(v) for k, v in [
    ("3b", "t_p2_3b"), ("nocheck", "t_p2_3b_nocheck"), ("oracle", "t_p2_3b_oracle"), ("1.5b", "t_p2_15b")]}
show("giai đoạn 2 test", {k: (v["correct"], v["ex"], v["ans"], v["sec_per_sql"], v["repaired"],
                             v["repair_ran"], v["kinds"]) for k, v in R["p2_test_rows"].items()})
R["p2_test_mcnemar"] = {
    "3b: p1->p2": mcnemar(T["3b"], T["p2_3b"]),
    "nocheck: p1->p2": mcnemar(T["nocheck"], T["p2_nocheck"]),
    "oracle: p1->p2": mcnemar(T["oracle"], T["p2_oracle"]),
    "1.5b: p1->p2": mcnemar(T["1.5b"], T["p2_1.5b"]),
    "p2: 1.5b->3b": mcnemar(T["p2_1.5b"], T["p2_3b"]),
    "3b p1 -> 1.5b p2": mcnemar(T["3b"], T["p2_1.5b"]),
    "p2: default->oracle": mcnemar(T["p2_3b"], T["p2_oracle"]),
    "p2 near: 3b p1->p2": mcnemar(T["3b"], T["p2_3b"], SETS["test"]["near"]),
    "p2 far: 3b p1->p2": mcnemar(T["3b"], T["p2_3b"], SETS["test"]["far"]),
}
show("McNemar test giai đoạn 2", R["p2_test_mcnemar"])
summ = jload(PRED / "phase2/test/test-phase2.summary.json")
R["p2_test_summary_check"] = {k: (v["vs_phase1"], round(v["vs_phase1"]["p"], 6)) for k, v in summ.items()}
show("đối chiếu test-phase2.summary.json", R["p2_test_summary_check"])

# SQL của default và no-check giai đoạn 2 giống nhau?
a, b = predictions("t_p2_3b"), predictions("t_p2_3b_nocheck")
R["p2_default_vs_nocheck_same_sql"] = [sum(a[q].get("sql") == b[q].get("sql") and a[q]["decision"] == b[q]["decision"]
                                          for q in a), len(a)]


# hỏi lại ở giai đoạn 2: có lặp SQL cũ không
def repairs(run: str) -> dict:
    P = predictions(run)
    rep = [p for p in P.values() if len(p.get("attempts", [])) == 2]
    same_sql = sum(1 for p in rep if p["attempts"][0]["sql"] == p["attempts"][1]["sql"])
    kinds = Counter(p["attempts"][0]["error_kind"] for p in rep)
    fixed = sum(1 for p in rep if p["attempts"][1]["error_kind"] is None)
    return {"repaired": len(rep), "same_sql": same_sql, "first_kinds": dict(kinds), "second_ran": fixed}


R["repairs"] = {k: repairs(v) for k, v in [("t_p1_3b", "t_p1_3b"), ("t_p2_3b", "t_p2_3b"),
                                           ("t_p2_1.5b", "t_p2_15b"), ("t_p1_1.5b", "t_p1_15b"),
                                           ("t_p2_oracle", "t_p2_3b_oracle"), ("d_p1_3b", "d_p1_3b")]}
show("hỏi lại", R["repairs"])

# số token trả lời lớn nhất (câu chạm 512)
def max_completion(run: str) -> dict:
    toks = [a["completion_tokens"] for p in predictions(run).values() for a in p.get("attempts", [])
            if a.get("completion_tokens") is not None]
    return {"max": max(toks) if toks else None, "at_512": sum(t >= 512 for t in toks)}


R["completion_tokens"] = {k: max_completion(v) for k, v in [
    ("t_p1_3b", "t_p1_3b"), ("t_p2_3b", "t_p2_3b"), ("t_p1_1.5b", "t_p1_15b"), ("t_p2_1.5b", "t_p2_15b"),
    ("q_q4_base", "q_q4_base"), ("q_f16_base", "q_f16_base"), ("q_q4_lora", "q_q4_lora"),
    ("q_f16_lora", "q_f16_lora")]}
show("token trả lời", R["completion_tokens"])


# ---------------------------------------------------------------- phân tích SQL ở mẫu xa (giai đoạn 2)
def sql_of(run: str, tpl: str, split: str = "test") -> list[tuple]:
    P, E = predictions(run), ex_details(run)
    return [(q, G[split][q]["lang"], E[q]["kind"], P[q].get("sql")) for q in sorted(G[split])
            if G[split][q]["template_id"] == tpl]


def far_analysis(run: str) -> dict:
    out = {}
    rows = sql_of(run, "token_top_receivers")
    out["token_top_receivers"] = {
        "kinds": dict(Counter(k for _, _, k, _ in rows)),
        "bare_E": sum(1 for *_, s in rows if s and "{E}" in s)}
    rows = sql_of(run, "address_largest_eth_sent")
    out["address_largest_eth_sent"] = {
        "kinds": dict(Counter(k for _, _, k, _ in rows)),
        "transaction_hash": sum(1 for *_, s in rows if s and "transaction_hash" in s),
        "limit1_frame_txhash": sum(1 for *_, s in rows if s and "transaction_hash" in s
                                   and re.search(r"LIMIT\s+1\b", s) and "SUM(" not in s.upper()),
        "sum_group_txhash": sum(1 for *_, s in rows if s and "transaction_hash" in s and "SUM(" in s.upper()),
        "max_value": sum(1 for *_, s in rows if s and re.search(r"MAX\(\s*value", s, re.I))}
    rows = sql_of(run, "class_top_contracts")
    out["class_top_contracts"] = {
        "kinds": dict(Counter(k for _, _, k, _ in rows)),
        "by_lang_kind": dict(Counter((l, k) for _, l, k, _ in rows)),
        "group_by_token_address": sum(1 for *_, s in rows if s and re.search(r"GROUP BY\s+token_address", s, re.I)),
        "group_by_address": sum(1 for *_, s in rows if s and re.search(r"GROUP BY\s+address\b", s, re.I)),
        "from_token_transfers": sum(1 for *_, s in rows if s and "token_transfers" in s)}
    rows = sql_of(run, "token_largest_transfer")
    out["token_largest_transfer"] = {
        "kinds": dict(Counter(k for _, _, k, _ in rows)),
        "sum": sum(1 for *_, s in rows if s and "SUM(" in s.upper()),
        "sum_group_limit1": sum(1 for *_, s in rows if s and "SUM(" in s.upper()
                                and re.search(r"GROUP BY\s+token_address", s, re.I) and re.search(r"LIMIT\s+1\b", s)),
        "max": sum(1 for *_, s in rows if s and "MAX(" in s.upper()),
        "order_limit1_no_sum": sum(1 for *_, s in rows if s and "SUM(" not in s.upper() and re.search(r"LIMIT\s+1\b", s)),
        "sum_varchar_error": sum(1 for q, *_ in rows
                                 if "sum(VARCHAR" in (predictions(run)[q]["attempts"][-1].get("error") or ""))
        if predictions(run)[rows[0][0]].get("attempts") is not None else None}
    for t in ("daily_avg_gas_price", "entity_failed_calls"):
        rows = sql_of(run, t)
        out[t] = {"kinds": dict(Counter(k for _, _, k, _ in rows))}
    return out


R["far_sql"] = {k: far_analysis(v) for k, v in [("p1_3b", "t_p1_3b"), ("p2_3b", "t_p2_3b"),
                                                 ("p2_oracle", "t_p2_3b_oracle"), ("p2_1.5b", "t_p2_15b"),
                                                 ("p1_1.5b", "t_p1_15b")]}
show("SQL ở mẫu xa", R["far_sql"])

# lỗi ở mẫu gần của giai đoạn 2, và một số lỗi đã biết của giai đoạn 1
def near_wrong(run: str) -> dict:
    E = ex_details(run)
    return dict(Counter(G["test"][q]["template_id"] for q in SETS["test"]["near"] if not E[q]["correct"]))


R["near_wrong"] = {k: near_wrong(v) for k, v in [("p1_3b", "t_p1_3b"), ("p2_3b", "t_p2_3b"), ("p2_1.5b", "t_p2_15b")]}
show("mẫu gần còn sai", R["near_wrong"])


def users_from(run: str) -> dict:
    P = predictions(run)
    rows = [(q, P[q].get("sql") or "") for q, g in G["test"].items() if g["template_id"] == "ambiguous_users"]
    return {"n": len(rows),
            "from_address_in_E": sum(1 for _, s in rows if re.search(r"from_address\s+IN\s+\{E1\}", s)),
            "token_address_in_E_on_transactions": sum(1 for _, s in rows if re.search(r"token_address\s+IN\s+\{E1\}", s)
                                                      and "FROM transactions" in s),
            "wrong_from": sum(1 for q, s in rows if re.search(r"from_address\s+IN\s+\{E1\}", s)
                              and not correct(run)[q])}


R["ambiguous_users"] = {k: users_from(v) for k, v in [("p1_3b", "t_p1_3b"), ("p2_3b", "t_p2_3b")]}
show("ambiguous_users", R["ambiguous_users"])

# daily_avg_gas_price giai đoạn 1: thiếu cột ngày
P1 = predictions("t_p1_3b")
rows = [(q, P1[q].get("sql") or "", ex_details("t_p1_3b")[q]["kind"]) for q, g in G["test"].items()
        if g["template_id"] == "daily_avg_gas_price"]
R["daily_gas_p1"] = {"wrong": [(q, G["test"][q]["question"], k) for q, s, k in rows if k != "correct"]}
show("daily_avg_gas_price p1", R["daily_gas_p1"])


# ---------------------------------------------------------------- dữ liệu huấn luyện: khung nào có/không
SFT = jlines(DATA / "train" / "sft.jsonl")
ans = [r["messages"][2]["content"] for r in SFT]
users = [r["messages"][1]["content"] for r in SFT]
R["train_frames"] = {
    "examples": len(SFT),
    "answers_with_hash_col": sum(1 for a in ans if re.search(r"\bhash\b", a)),
    "answers_with_transaction_hash": sum(1 for a in ans if "transaction_hash" in a),
    "answers_with_limit_1": sum(1 for a in ans if re.search(r"LIMIT\s+1\b", a)),
    "answers_with_limit": sum(1 for a in ans if re.search(r"LIMIT\s+\d+", a)),
    "answers_group_by_token_address": sum(1 for a in ans if re.search(r"GROUP BY\s+token_address", a)),
    "answers_group_by_to_address": sum(1 for a in ans if re.search(r"GROUP BY\s+to_address", a)),
    "answers_group_by_from_address": sum(1 for a in ans if re.search(r"GROUP BY\s+from_address", a)),
    "topk_templates": dict(Counter(r["template_id"] for r, a in zip(SFT, ans) if re.search(r"LIMIT\s+\d+", a))),
    "prompts_with_bare_E": sum(1 for u in users if "{E}" in u),
    "answers_with_max": sum(1 for a in ans if "MAX(" in a.upper()),
    "answers_with_transaction_type_3": sum(1 for a in ans if "transaction_type = 3" in a),
    "answers_with_to_address_is_null": sum(1 for a in ans if "to_address IS NULL" in a),
    "answers_with_receipt_status_0": sum(1 for a in ans if "receipt_status = 0" in a),
    "answers_with_cast_date": sum(1 for a in ans if "CAST(block_timestamp AS DATE)" in a),
    "answers_with_avg": sum(1 for a in ans if "AVG(" in a.upper()),
    "answers_with_avg_and_cast_date": sum(1 for a in ans if "AVG(" in a.upper() and "AS DATE" in a),
}
show("khung SQL trong dữ liệu huấn luyện", R["train_frames"])

# evidence có {E} chưa gán trên test
PT = {r["question_id"]: r for r in jlines(DATA / "prompts" / "test.predictions.prompts.jsonl")}
bare = [q for q, r in PT.items() if r.get("messages") and "{E}" in r["messages"][1]["content"]]
R["test_bare_E_prompts"] = dict(Counter(G["test"][q]["template_id"] for q in bare))
show("prompt test có {E} chưa gán", R["test_bare_E_prompts"])

# ---------------------------------------------------------------- 5.6 lượng tử hoá
QS = jload(PRED / "phase2/quant/dev-phase2-quant.summary.json")
Q = {k: correct(k) for k in ("q_q4_base", "q_q4_lora", "q_f16_base", "q_f16_lora")}


def literal_instead(run: str) -> int:
    """Câu mà SQL (lần thử duy nhất) thiếu ít nhất một ký hiệu giữ chỗ của bản ghi liên kết
    và có hằng địa chỉ 0x... (ký hiệu giữ chỗ bị thay bằng địa chỉ cụ thể)."""
    lk = linking("dev")
    n = 0
    for q, p in predictions(run).items():
        if p["decision"] != "sql" or not p.get("sql"):
            continue
        want = {f"{{{m['placeholder']}}}" for m in lk[q]["mentions"] if m.get("placeholder")}
        have = set(PLACEHOLDER_RE.findall(p["sql"]))
        if want - have and ADDRESS_RE.search(p["sql"]):
            n += 1
    return n


def missing_ph(run: str) -> int:
    lk = linking("dev")
    n = 0
    for q, p in predictions(run).items():
        if p["decision"] != "sql" or not p.get("sql"):
            continue
        want = {f"{{{m['placeholder']}}}" for m in lk[q]["mentions"] if m.get("placeholder")}
        if want - set(PLACEHOLDER_RE.findall(p["sql"])):
            n += 1
    return n


def same_sql(a: str, b: str) -> list[int]:
    A, B = predictions(a), predictions(b)
    ids = [q for q in A if A[q]["decision"] == "sql"]
    return [sum(A[q].get("sql") == B[q].get("sql") for q in ids), len(ids)]


R["quant"] = {
    "counts": {k: [sum(v.values()), len(v)] for k, v in Q.items()},
    "base fp16 vs q4": mcnemar(Q["q_q4_base"], Q["q_f16_base"]),
    "lora fp16 vs q4": mcnemar(Q["q_q4_lora"], Q["q_f16_lora"]),
    "lora at q4": mcnemar(Q["q_q4_base"], Q["q_q4_lora"]),
    "lora at fp16": mcnemar(Q["q_f16_base"], Q["q_f16_lora"]),
    "same_sql_base": same_sql("q_q4_base", "q_f16_base"),
    "same_sql_lora": same_sql("q_q4_lora", "q_f16_lora"),
    "literal_instead_of_placeholder": {k: literal_instead(k) for k in Q},
    "missing_placeholder": {k: missing_ph(k) for k in Q},
    "summary_pairs": QS["pairs"],
    "fp16_lora_extra_wrong": [(q, G["dev"][q]["template_id"], G["dev"][q]["lang"])
                              for q in Q["q_q4_lora"] if Q["q_q4_lora"][q] and not Q["q_f16_lora"][q]],
    "f16_base_extra_wrong_literal": None,
}
# trong số câu fp16 base sai thêm, bao nhiêu câu thuộc kiểu viết địa chỉ thay ký hiệu giữ chỗ
lk = linking("dev")
Pf = predictions("q_f16_base")
extra = [q for q in Q["q_q4_base"] if Q["q_q4_base"][q] and not Q["q_f16_base"][q]]


def is_literal(p, q):
    if not p.get("sql"):
        return False
    want = {f"{{{m['placeholder']}}}" for m in lk[q]["mentions"] if m.get("placeholder")}
    return bool(want - set(PLACEHOLDER_RE.findall(p["sql"]))) and bool(ADDRESS_RE.search(p["sql"]))


R["quant"]["f16_base_extra_wrong_literal"] = [sum(is_literal(Pf[q], q) for q in extra), len(extra)]


def is_missing(p, q):
    if not p.get("sql"):
        return False
    want = {f"{{{m['placeholder']}}}" for m in lk[q]["mentions"] if m.get("placeholder")}
    return bool(want - set(PLACEHOLDER_RE.findall(p["sql"])))


R["quant"]["f16_base_extra_wrong_missing_placeholder"] = [sum(is_missing(Pf[q], q) for q in extra), len(extra)]
gen = jload(REPO / "models" / "lora" / "3b-fp16" / "generate.json")
R["quant"]["fp16_kernel"] = {k: gen.get(k) for k in ("wall_seconds", "started", "finished")}
R["quant"]["fp16_kernel_keys"] = list(gen.keys())
show("lượng tử hoá", R["quant"])

# ---------------------------------------------------------------- độ nhạy với cách viết prompt (dev)
PD = {r["question_id"]: r for r in jlines(DATA / "prompts" / "dev.predictions.prompts.jsonl")}
PO = {r["question_id"]: r for r in jlines(DATA / "prompts" / "dev.prompts.jsonl")}


def evidence_lines(r: dict) -> list[str]:
    u = r["messages"][1]["content"]
    ev = u.split("### Evidence", 1)[1].split("### Question", 1)[0]
    return [x for x in ev.strip().splitlines()]


diff_q, diff_kind = [], Counter()
for q in PD:
    a, b = PD[q], PO[q]
    if a.get("messages") is None or b.get("messages") is None:
        continue
    if a["messages"] == b["messages"]:
        continue
    diff_q.append(q)
    la, lb = evidence_lines(a), evidence_lines(b)
    strip_quote = lambda s: re.sub(r'^-- "[^"]*":', '-- "":', s)  # noqa: E731
    only_quotes = [strip_quote(x) for x in la] == [strip_quote(x) for x in lb]
    same_head = a["messages"][0] == b["messages"][0] and \
        a["messages"][1]["content"].split("### Evidence")[0] == b["messages"][1]["content"].split("### Evidence")[0]
    reordered = (not only_quotes) and sorted(strip_quote(x) for x in la) == sorted(strip_quote(x) for x in lb)
    diff_kind["only_quote_text" if only_quotes else "property_lines_reordered" if reordered else "other"] += 1
    diff_kind["system_and_schema_identical"] += same_head
dc = mcnemar(D["3b"], D["oracle"])
changed = [q for q in D["3b"] if D["3b"][q] != D["oracle"][q]]
R["prompt_sensitivity_dev"] = {
    "prompts_differ": len(diff_q), "of_sql_prompts": sum(1 for r in PD.values() if r.get("messages")),
    "diff_kinds": dict(diff_kind),
    "changed_questions": len(changed), "better_worse": dc,
    "changed_in_diff_prompts": sum(1 for q in changed if q in diff_q),
}
show("độ nhạy prompt (dev, mặc định vs liên kết chuẩn)", R["prompt_sensitivity_dev"])

# ---------------------------------------------------------------- dev -> test
R["dev_to_test"] = {
    "p1_3b": [R["p1_test"]["3b"]["dev"]["ex"], R["p1_test"]["3b"]["test"]["ex"]],
    "p1_1.5b": [R["p1_test"]["1.5b"]["dev"]["ex"], R["p1_test"]["1.5b"]["test"]["ex"]],
    "p2_3b": [R["p2_dev_rows"]["3b_e2"]["ex"], R["p2_test_rows"]["3b"]["ex"]],
    "p2_1.5b": [R["p2_dev_rows"]["1.5b_e2"]["ex"], R["p2_test_rows"]["1.5b"]["ex"]],
}
R["dev_to_test_exact"] = {
    "p1_3b": 159 / 177 - 252 / 328, "p2_3b": 173 / 177 - 267 / 328, "p2_1.5b": 170 / 177 - 265 / 328,
    "p1_1.5b": 106 / 177 - 201 / 328,
}
show("dev -> test", {**R["dev_to_test"], **{k + "_drop": round(v, 3) for k, v in R["dev_to_test_exact"].items()}})

# ---------------------------------------------------------------- huấn luyện
TR = {}
for m in ("1.5b", "3b"):
    d = jload(REPO / "models" / "lora" / f"{m}-run" / "run.json")
    lh = d["log_history"]
    tr = [(x["step"], x["loss"]) for x in lh if "loss" in x]
    ev = [(x["step"], x["eval_loss"]) for x in lh if "eval_loss" in x]
    secs = [x["seconds"] for x in d["steps"]]
    first_below = {th: next((s for s, l in tr if l < th), None) for th in (0.01, 0.001)}
    TR[m] = {"wall_h": round(d["wall_seconds"] / 3600, 2), "train_runtime_h": round(d["train_result"]["train_runtime"] / 3600, 2),
             "s_per_step_mean": round(statistics.mean(secs), 1), "steps": len(secs),
             "max_allocated_gb": max(x["max_allocated_gb"] for x in d["steps"]),
             "max_reserved_gb": max(x["max_reserved_gb"] for x in d["steps"]),
             "eval_before": d["eval_before"]["eval_loss"], "eval": ev,
             "train_first": tr[:3], "train_last": tr[-3:], "first_step_below": first_below,
             "loss_from_step100_min_max": [min(l for s, l in tr if s >= 100), max(l for s, l in tr if s >= 100)],
             "loss_epoch1_last10_mean": statistics.mean(l for s, l in tr if 108 <= s <= 117),
             "loss_epoch2_last10_mean": statistics.mean(l for s, l in tr if 225 <= s <= 234),
             "started": d["started"], "finished": d["finished"], "stopped_early": d["stopped_early"],
             "gpu": d["environment"]["gpus"]}
    TR[m]["curve"] = tr
R["training"] = {m: {k: v for k, v in TR[m].items() if k != "curve"} for m in TR}
show("huấn luyện", R["training"])
dump("loss_curve.json", {m: TR[m]["curve"] for m in TR} | {"eval": {m: TR[m]["eval"] for m in TR},
                                                           "eval_before": {m: TR[m]["eval_before"] for m in TR}})

# ---------------------------------------------------------------- mốc thời gian S0-S9
R["timeline"] = {
    "S0_phase1_freeze": jload(PRED / "phase1/dev/phase1-freeze.json")["created"],
    "S3_train_freeze": jload(DATA / "train" / "freeze.json")["created"],
    "S4_log_first_last": [(PRED / "phase1/test/test-phase1.log").read_text().splitlines()[0][:19],
                          (PRED / "phase1/test/test-phase1.log").read_text().splitlines()[-1][:19]],
    "S5_train_1.5b": [TR["1.5b"]["started"], TR["1.5b"]["finished"]],
    "S6_train_3b": [TR["3b"]["started"], TR["3b"]["finished"]],
    "S7_quant_log_first":
        (PRED / "phase2/quant/dev-phase2-quant.log").read_text().splitlines()[0][:19],
    "S8_log_first_last": [(PRED / "phase2/test/test-phase2.log").read_text().splitlines()[0][:19],
                          (PRED / "phase2/test/test-phase2.log").read_text().splitlines()[-1][:19]],
    "dev_phase2_logs": [(PRED / f"phase2/dev/dev-phase2-{m}.log").read_text().splitlines()[0][:19]
                        for m in ("1.5b", "3b")],
    "benchmark_created": BM["created"], "train_created": TM["created"],
}
show("mốc thời gian", R["timeline"])

# ---------------------------------------------------------------- p của khung (đối chiếu)
R["p_values_check"] = {
    "34/0": binom_two_sided(34, 0), "20/9": binom_two_sided(20, 9), "9/2": binom_two_sided(9, 2),
    "27/12": binom_two_sided(27, 12), "64/0": binom_two_sided(64, 0), "26/15": binom_two_sided(26, 15),
    "25/12": binom_two_sided(25, 12), "2/0": binom_two_sided(2, 0), "3/0": binom_two_sided(3, 0),
    "18/4": binom_two_sided(18, 4), "4/1": binom_two_sided(4, 1), "18/7": binom_two_sided(18, 7),
    "0/5": binom_two_sided(0, 5), "2/44": binom_two_sided(2, 44), "57/8": binom_two_sided(57, 8),
}
show("p", {k: (v, fmt_p(v)) for k, v in R["p_values_check"].items()})

# ---------------------------------------------------------------- bổ sung sau rà soát độc lập
RV: dict = {}
DBF = Path(__file__).resolve().parent / "ket-qua" / "ch5_db.json"
if DBF.is_file():
    db = jload(DBF)["largest_side_measure"]["runs"]

    def side(run: str, key: str) -> dict[str, bool]:
        c = dict(correct(run))
        for q in db[key]["extra_with_gold_amount"]:
            c[q] = True
        return c

    RV["side_measure_mcnemar"] = {
        "3b p1->p2": mcnemar(side("t_p1_3b", "p1_3b"), side("t_p2_3b", "p2_3b")),
        "oracle p1->p2": mcnemar(side("t_p1_3b_oracle", "p1_oracle"), side("t_p2_3b_oracle", "p2_oracle")),
        "3b p1 -> 1.5b p2": mcnemar(side("t_p1_3b", "p1_3b"), side("t_p2_15b", "p2_1.5b")),
        "1.5b p1->p2": mcnemar(side("t_p1_15b", "p1_1.5b"), side("t_p2_15b", "p2_1.5b")),
    }
RV["3b_p1_vs_1.5b_p2_near_far"] = {"near": mcnemar(T["3b"], T["p2_1.5b"], SETS["test"]["near"]),
                                    "far": mcnemar(T["3b"], T["p2_1.5b"], SETS["test"]["far"])}
RV["1.5b_p1_p2_near_far"] = {"near": mcnemar(T["1.5b"], T["p2_1.5b"], SETS["test"]["near"]),
                             "far": mcnemar(T["1.5b"], T["p2_1.5b"], SETS["test"]["far"])}
# bỏ khối gợi ý: nhóm F và câu có đích có tên
NE, PNE = ex_details("t_p1_3b_noev"), predictions("t_p1_3b_noev")
grp = lambda q: BM["templates"][G["test"][q]["template_id"]]["group"]  # noqa: E731
Fq = [q for q in G["test"] if grp(q) == "plain"]
named_ans = [q for q in answerable("test") if grp(q) != "plain"]
feat = Counter()
for q in Fq:
    if NE[q]["correct"]:
        continue
    g, s_ = G["test"][q]["gold_sql"], PNE[q].get("sql") or ""
    feat["wrong"] += 1
    feat["missing_receipt_status"] += "receipt_status = 1" in g and "receipt_status" not in s_
    feat["missing_1e18"] += "1e18" in g and not re.search(r"1e18|10\^18|POWER\(10,\s*18\)|1000000000000000000", s_, re.I)
    feat["wrong_gas_price_column"] += "receipt_effective_gas_price" in g and "receipt_effective_gas_price" not in s_
RV["noev"] = {"F_total": len(Fq), "F_correct_templates": dict(Counter(G["test"][q]["template_id"] for q in Fq if NE[q]["correct"])),
              "named_answerable": [sum(NE[q]["correct"] for q in named_ans), len(named_ans)], "F_wrong_features": dict(feat)}
# giai đoạn 1, các mẫu xa yếu nhất: nguyên nhân thấy trong SQL
P1s, E1s = predictions("t_p1_3b"), ex_details("t_p1_3b")
def rows_of(t):
    return [(q, G["test"][q]["lang"], E1s[q]["kind"], re.sub(r"\s+", " ", P1s[q].get("sql") or ""))
            for q in sorted(G["test"]) if G["test"][q]["template_id"] == t]
dg = [r for r in rows_of("daily_avg_gas_price") if r[2] != "correct"]
ttr = [r for r in rows_of("token_top_receivers") if r[2] != "correct"]
ctc = [r for r in rows_of("class_top_contracts") if r[2] != "correct"]
RV["p1_far_causes"] = {
    "daily_wrong": len(dg),
    "daily_group_by_day_without_day_column": sum(1 for *_, s_ in dg if "GROUP BY" in s_ and " AS day" not in s_.split(" FROM ")[0]
                                                 and "block_timestamp" not in s_.split(" FROM ")[0]),
    "daily_no_group_by": sum(1 for *_, s_ in dg if "GROUP BY" not in s_),
    "ttr_wrong": len(ttr),
    "ttr_vi_no_decimals_division": [q for q, l, _, s_ in ttr if l == "vi" and not re.search(r"/\s*1e\d+", s_)],
    "ttr_en_E1_as_to_address": [q for q, l, _, s_ in ttr if l == "en" and re.search(r"to_address\s+IN\s+\{E1\}", s_)],
    "ctc_abstained": sum(1 for r in ctc if r[2] == "abstained"),
    "ctc_join_contracts": sum(1 for *_, s_ in ctc if re.search(r"(FROM|JOIN)\s+contracts", s_)),
}
RV["address_eth_received_names"] = [(q, [m["text"] for m in G["test"][q]["mentions"]], T["3b"][q])
                                    for q in sorted(G["test"]) if G["test"][q]["template_id"] == "address_eth_received"]
RV["entity_top_callers_dev"] = {k: TPLD[k]["entity_top_callers"] for k in TPLD}
RV["dev_test_near_far"] = {
    "p1_3b_dev": {k: R["splits"]["d_p1_3b"][k] for k in ("answerable", "near", "far")},
    "p1_3b_test": {k: R["splits"]["t_p1_3b"][k] for k in ("answerable", "near", "far")},
    "p2_3b_dev": {k: R["splits"]["d_p2_3b_e2"][k] for k in ("answerable", "near", "far")},
    "p2_3b_test": {k: R["splits"]["t_p2_3b"][k] for k in ("answerable", "near", "far")},
}
RV["held_out_near_mcnemar"] = {
    "held_out": mcnemar(T["3b"], T["p2_3b"], [q for q in SETS["test"]["near"] if EXPO["test"][q] == "held_out"]),
    "not_held_out": mcnemar(T["3b"], T["p2_3b"], [q for q in SETS["test"]["near"] if EXPO["test"][q] == "not_held_out"]),
}
RV["sense_differ_mcnemar"] = {"p1 default->oracle": mcnemar(T["3b"], T["oracle"], mis_ids),
                              "3b p1->p2": mcnemar(T["3b"], T["p2_3b"], mis_ids)}
RV["base_15b_transaction_hash"] = R["far_sql"]["p1_1.5b"]["address_largest_eth_sent"]["transaction_hash"]
R["review"] = RV
show("bổ sung sau rà soát", RV)

dump("ch5_so_lieu.json", R)
print("\nĐã ghi phan-tich/ket-qua/ch5_so_lieu.json")
