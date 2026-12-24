#!/usr/bin/env bash
# Task 10 of the thesis revision (docs/baseline-no-linker.md, "Việc 10"): the three baselines
# without entity resolution, A1 (--entities none), A2 (kb-tables), A3 (retrieved), on the
# two-month test set, ONCE each, with the configuration locked in docs/baseline-no-linker.md
# ("Khoá cấu hình"). Model: Qwen2.5-Coder-3B Q4_K_M of phase 1, no adapter. The main system is
# not run again: its result is data/predictions/multi/test.predictions.prompts.<3B>.ex-details.jsonl.
# About 3 hours on the GTX 1650; nothing leaves the machine.
#
#   bash scripts/baseline/test.sh                           # the whole run (resumes)
#   bash scripts/baseline/test.sh --check                   # only the preconditions (no GPU)
#   bash scripts/baseline/test.sh --rerun-after-crash TAG   # after a machine failure only
#
# 1. Preconditions: HEAD is the locked commit and nothing tracked differs except the
#    pre-registration, this script and the test outputs of this run; the locked files have the
#    SHA256 of the lock table; the prompts were built from data/linking-multi/test.predictions.jsonl
#    and hold exactly the questions of the test set; the database is the two-month one of the
#    manifest and has not changed since before the dev runs; the model is the GGUF of the dev
#    runs; port 8080 is free; no other copy of this script runs.
# 2. For each baseline, in the order A1, A2, A3: a fresh llama-server with its own log
#    (server-3b.test-<tag>.log), generate-sql, stop the server, evaluate-sql, then the checks
#    below. The FIRST failure of any step stops the whole script (exit 1), so that its cause is
#    known before the next baseline uses its only test run.
#    - A baseline whose meta file exists is done and is never generated again (scoring and the
#      checks run again only if missing / always, they change nothing).
#    - A baseline with a <pred>.started marker but no meta file was cut off. The script stops,
#      unless given --rerun-after-crash with that one tag: use it only once the cause is known to
#      be a machine failure (server died, power cut), the only rerun the rules allow, and record
#      why in docs/baseline-no-linker.md. The marker, partial output and both logs of the cut-off
#      attempt are kept as <file>.crashed-<time>. A pipeline error is never a reason to rerun.
# 3. Checks of each run, which change nothing: the run's prompts (locked SHA256), linker records,
#    model, server build, context, adapters and generation parameters are those of the lock and of
#    the dev runs; no prompt was skipped for lack of context; every test question has one
#    prediction and one scored line; the scorer did not put the linker's addresses into the
#    baseline SQL; the server log shows no generation cut by the context.
#
# Log: data/predictions/baseline/test.log; summary: test.summary.json beside it.
set -euo pipefail
cd "$(dirname "$0")/../.."

LLAMA=${LLAMA:-$HOME/opt/llama.cpp/src-b12032/build/bin/llama-server}
PORT=8080
LOCKED_COMMIT=6c53129
DB=data/db/ethereum_2026-09_2026-10.duckdb
B=data/benchmark-multi
LK=data/linking-multi/test.predictions.jsonl
PR=data/prompts-multi
P=data/predictions/baseline
LOG=$P/test.log
M3=qwen2.5-coder-3b-instruct-q4_k_m
TAGS=(no-entities kb-tables retrieved)  # A1, A2, A3: this order
SERVER_PID=""

mkdir -p "$P"
log() { echo "$(date '+%F %T') $*" | tee -a "$LOG"; }

exec 9> "$P/test.lock"
flock -n 9 || { log "another copy of scripts/baseline/test.sh is running"; exit 1; }

MODE=run RERUN=""
case "${1:-}" in
  "") [ $# -eq 0 ] || { log "unexpected arguments: $*"; exit 1; } ;;
  --check) MODE=check; [ $# -eq 1 ] || { log "unexpected arguments: $*"; exit 1; } ;;
  --rerun-after-crash)
    RERUN=${2:-}
    [ $# -eq 2 ] || { log "usage: --rerun-after-crash TAG"; exit 1; }
    case " ${TAGS[*]} " in *" $RERUN "*) ;; *) log "--rerun-after-crash needs one of: ${TAGS[*]}"; exit 1 ;; esac ;;
  *) log "unknown option ${1}"; exit 1 ;;
esac

healthy() { curl -s -m 2 "http://127.0.0.1:$PORT/health" | grep -q '"ok"'; }

stop_server() {
  if [ -n "$SERVER_PID" ] && kill -0 "$SERVER_PID" 2>/dev/null; then
    kill "$SERVER_PID"
    wait "$SERVER_PID" 2>/dev/null || true
  fi
  SERVER_PID=""
}
trap stop_server EXIT

fail() { stop_server; log "STOPPED: $*"; exit 1; }

keep_aside() {  # file, stamp: move an existing file to <file>.crashed-<stamp>
  if [ -e "$1" ]; then mv "$1" "$1.crashed-$2"; log "  kept $1 as $1.crashed-$2"; fi
}

start_server() {  # tag: a fresh llama-server with its own log
  local tag=$1
  stop_server
  keep_aside "$P/server-3b.test-$tag.log" "$(date '+%Y%m%d-%H%M%S')"  # an earlier failed start
  "$LLAMA" -m "$PWD/models/$M3.gguf" -c 8192 -ngl 99 -fa on -np 1 --cache-ram 0 --port $PORT \
    > "$P/server-3b.test-$tag.log" 2>&1 9>&- &
  SERVER_PID=$!
  for _ in $(seq 1 300); do
    if ! kill -0 "$SERVER_PID" 2>/dev/null; then log "llama-server died: $tag"; return 1; fi
    if healthy; then log "llama-server ready for $tag (pid $SERVER_PID)"; return 0; fi
    sleep 1
  done
  log "llama-server not ready after 300 s: $tag"
  return 1
}

# ---- 1. preconditions ------------------------------------------------------------------------
log "baselines on test (task 10): preconditions ($MODE${RERUN:+, rerun $RERUN})"
if ! uv run python - "$LOCKED_COMMIT" "$DB" "$B" "$LK" "$PR" "$P" "$M3" <<'PY' 2>&1 | tee -a "$LOG"; then
import hashlib, json, os, subprocess, sys, time
from pathlib import Path

import duckdb

commit, db, bench, linking, prompts_dir, pred_dir, model = sys.argv[1:]
bench, prompts_dir, pred_dir = Path(bench), Path(prompts_dir), Path(pred_dir)

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout

head = git("rev-parse", "HEAD").strip()
if not head.startswith(commit):
    sys.exit(f"HEAD is {head[:7]}, the configuration was locked at {commit}")
# Only the pre-registration, this script, the test outputs of this run and the analysis script
# written during it (it reads the outputs, the run does not read it) may differ.
allowed = ("docs/baseline-no-linker.md", "scripts/baseline/", f"{pred_dir}/test.",
           f"{pred_dir}/server-3b.test-", "thesis/thesis-report/phan-tich/duong_co_so.py")
dirty = [line[3:] for line in git("status", "--porcelain", "--untracked-files=all").splitlines()]
dirty = [p for p in dirty if not p.startswith(allowed)]
if dirty:
    sys.exit(f"files differ from {commit}: {dirty[:10]}")

LOCKED = {  # docs/baseline-no-linker.md, "Khoá cấu hình"
    "data/prompts-multi/test.predictions.prompts.no-entities.jsonl":
        "425be542f6a047e1cb001325ec7faf2b889d83d09b1b1d11c97a333483a8e132",
    "data/prompts-multi/test.predictions.prompts.kb-tables.jsonl":
        "2a59f87744670a58021e6644ee010df046df681356fa8bde7fb7eb707093df9c",
    "data/prompts-multi/test.predictions.prompts.retrieved.jsonl":
        "313d5e63b89ea3ee4030417c3d14a699899e936ed07d0bc0058babbac2f0fa2e",
    "src/eth_nl2sql/sql/prompt.py":
        "13cafa856bf3ca20909563b9cc2371060964a79fb2cbba4541eebc3db708fa01",
    "src/eth_nl2sql/sql/retrieval.py":
        "63ee1229ee69975675e18c6cec33b20dfde8339722442341421d040b84d01749",
}
bad = [p for p, h in LOCKED.items() if sha(p) != h]
if bad:
    sys.exit(f"not the locked files: {bad}")

manifest = json.loads((bench / "manifest.json").read_text())
for name, info in manifest["files"].items():
    if sha(bench / name) != info["sha256"]:
        sys.exit(f"{bench / name} is not the file of its manifest")
with duckdb.connect(db, read_only=True) as con:
    build = dict(con.execute("SELECT key, value FROM meta.build").fetchall())
if [build["window_start"], build["window_end_exclusive"]] != manifest["data_window"]:
    sys.exit(f"{db} holds {build['window_start']}..{build['window_end_exclusive']}, "
             f"the set was built on {manifest['data_window']}")
# The database is the one the dev runs and the lock used: not written since before them.
devs = sorted(pred_dir.glob(f"dev.predictions.prompts.*.{model}.jsonl.meta.json"))
first_dev = min(json.loads(p.read_text())["started"] for p in devs)
db_time = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(os.path.getmtime(db)))
if db_time >= first_dev:
    sys.exit(f"{db} was written at {db_time}, after the first dev run ({first_dev})")

gold = [json.loads(l)["question_id"] for l in open(bench / "test.jsonl")]
links = [json.loads(l)["question_id"] for l in open(linking)]
if links != gold:
    sys.exit(f"{linking} does not link the questions of the test set")
for tag, entities in (("no-entities", "none"), ("kb-tables", "kb-tables"), ("retrieved", "retrieved")):
    path = prompts_dir / f"test.predictions.prompts.{tag}.jsonl"
    meta = json.loads(Path(f"{path}.meta.json").read_text())
    if meta["input"] != linking or meta["options"].get("entities") != entities:
        sys.exit(f"{path}: built from {meta['input']} with {meta['options']}")
    if meta.get("class_rank") != "question":
        sys.exit(f"{path}: class_rank {meta.get('class_rank')}")
    if [json.loads(l)["question_id"] for l in open(path)] != gold:
        sys.exit(f"{path} does not hold the questions of the test set")

dev = json.loads((pred_dir / f"dev.predictions.prompts.retrieved.{model}.jsonl.meta.json").read_text())
if sha(f"models/{model}.gguf") != dev["model_sha256"]:
    sys.exit(f"models/{model}.gguf is not the model of the dev runs")
print(f"HEAD {head[:7]}; locked prompts and code; set, linker records and database match "
      f"(database written {db_time}); model {dev['model_sha256'][:12]}")
PY
  log "preconditions FAILED"
  exit 1
fi
if healthy; then
  log "port $PORT is busy: stop the running llama-server first"
  exit 1
fi
[ -x "$LLAMA" ] || { log "no llama-server at $LLAMA"; exit 1; }
CUT=()
for tag in "${TAGS[@]}"; do
  pred=$P/test.predictions.prompts.$tag.$M3.jsonl
  if [ -s "$pred.meta.json" ]; then state="generated (never generated again)"
  elif [ -e "$pred.started" ]; then state="CUT OFF at $(cat "$pred.started"): needs --rerun-after-crash $tag"; CUT+=("$tag")
  else state="not run"; fi
  log "  $tag: $state"
done
for tag in "${CUT[@]}"; do
  if [ "$tag" != "$RERUN" ]; then
    log "$tag was cut off: find the cause; rerun only after a machine failure (--rerun-after-crash $tag)"
    exit 1
  fi
done
if [ -n "$RERUN" ] && [ "${CUT[*]:-}" != "$RERUN" ]; then
  log "--rerun-after-crash $RERUN: $RERUN was not cut off"
  exit 1
fi
if [ "$MODE" = check ]; then
  log "preconditions hold (--check: stopping here)"
  exit 0
fi
START=$(date +%s)
log "run started"

# ---- 3. the checks of one run (they change nothing) -------------------------------------------
check_run() {  # tag
  uv run python - "$1" "$P" "$PR" "$B" "$LK" "$M3" <<'PY' 2>&1 | tee -a "$LOG"
import hashlib, json, re, sys
from collections import Counter
from pathlib import Path

tag, pred_dir, prompts_dir, bench, linking, model = sys.argv[1:]
pred_dir, prompts_dir, bench = Path(pred_dir), Path(prompts_dir), Path(bench)
LOCKED = {  # docs/baseline-no-linker.md, "Khoá cấu hình"
    "no-entities": "425be542f6a047e1cb001325ec7faf2b889d83d09b1b1d11c97a333483a8e132",
    "kb-tables": "2a59f87744670a58021e6644ee010df046df681356fa8bde7fb7eb707093df9c",
    "retrieved": "313d5e63b89ea3ee4030417c3d14a699899e936ed07d0bc0058babbac2f0fa2e",
}
code = {"no-entities": "A1", "kb-tables": "A2", "retrieved": "A3"}[tag]

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

gold = [json.loads(l) for l in open(bench / "test.jsonl")]
ids = [g["question_id"] for g in gold]
answerable = {g["question_id"] for g in gold if g["gold_sql"]}
prompts = [json.loads(l) for l in open(prompts_dir / f"test.predictions.prompts.{tag}.jsonl")]
decisions = dict(Counter(p["decision"] for p in prompts))
pred = pred_dir / f"test.predictions.prompts.{tag}.{model}.jsonl"
base = pred.with_suffix("")
meta = json.loads(Path(f"{pred}.meta.json").read_text())
report = json.loads(Path(f"{base}.ex.json").read_text())
dev = json.loads((pred_dir / f"dev.predictions.prompts.{tag}.{model}.jsonl.meta.json").read_text())
s, server, gen = meta["summary"], meta["server"], meta["generation"]

want = {"prompts_sha256": LOCKED[tag], "linking": linking, "linking_sha256": sha(linking),
        "entities": {"no-entities": "none"}.get(tag, tag), "limit": None, "adapter": None,
        "model_sha256": dev["model_sha256"], "build_info": dev["server"]["build_info"],
        "n_ctx": 8192, "lora_adapters": [], "sql_timeout": 30.0,
        "max_tokens": 1024, "temperature": 0.0, "seed": 0, "max_attempts": 2,
        "placeholder_check": True, "skipped": 0, "decisions": decisions}
have = {"prompts_sha256": meta["prompts_sha256"], "linking": meta["linking"],
        "linking_sha256": meta["linking_sha256"], "entities": meta["prompt_options"].get("entities"),
        "limit": meta["limit"], "adapter": meta["adapter"], "model_sha256": meta["model_sha256"],
        "build_info": server.get("build_info"), "n_ctx": server.get("n_ctx"),
        "lora_adapters": server.get("lora_adapters"), "sql_timeout": meta["sql_timeout"],
        **{k: gen.get(k) for k in ("max_tokens", "temperature", "seed", "max_attempts", "placeholder_check")},
        "skipped": s.get("skipped"), "decisions": {k: v for k, v in s["decisions"].items() if v}}
problems = [f"{k}: {have[k]!r}, expected {want[k]!r}" for k in want if have[k] != want[k]]
preds = [json.loads(l) for l in open(pred)]
details = [json.loads(l) for l in open(f"{base}.ex-details.jsonl")]
if [p["question_id"] for p in preds] != ids or [d["question_id"] for d in details] != ids:
    problems.append(f"predictions or details do not hold the {len(ids)} test questions in order")
if any("skipped" in p for p in preds):
    problems.append("a prediction was skipped")
if report.get("placeholder_addresses") != "none (baseline without entity linking)":
    problems.append(f"scored with placeholder_addresses {report.get('placeholder_addresses')}")
if report["overall"]["questions"] != len(ids):
    problems.append(f"report scores {report['overall']['questions']} questions")
log = pred_dir / f"server-3b.test-{tag}.log"
released = re.findall(r"stop processing: n_tokens = (\d+), truncated = (\d+)",
                      log.read_text(errors="replace")) if log.is_file() else []
cut = sum(t != "0" for _, t in released)
if cut or not released:
    problems.append(f"{log}: {len(released)} generations, {cut} cut by the context")
ans = [d["correct"] for d in details if d["question_id"] in answerable]
row = {"tag": tag, "started": meta["started"], "wall_seconds": meta["wall_seconds"],
       "ex": report["overall"]["ex"], "correct": report["overall"]["correct"],
       "questions": report["overall"]["questions"], "answerable_correct": sum(ans),
       "answerable": len(ans), "kinds": report["kinds"], "asked": s["asked"],
       "repaired": s.get("repaired"), "repair_ran": s.get("repair_ran"),
       "repair_skipped": s.get("repair_skipped"), "seconds_per_question": s.get("seconds_per_question"),
       "server_generations": len(released), "server_truncated": cut,
       "max_n_tokens": max((int(n) for n, _ in released), default=None), "checks_failed": problems}
path = pred_dir / "test.summary.json"
summary = json.loads(path.read_text()) if path.is_file() else {}
summary[code] = row
path.write_text(json.dumps(summary, indent=1) + "\n")
print(f"{code} {tag}: EX {row['correct']}/{row['questions']} = {row['ex']:.3f}; answerable "
      f"{row['answerable_correct']}/{row['answerable']}; {row['wall_seconds']:.0f} s; repair_skipped "
      f"{row['repair_skipped']}; server {len(released)} generations, max {row['max_n_tokens']} tokens, "
      f"{cut} cut")
for p in problems:
    print(f"check FAILED ({tag}): {p}")
sys.exit(1 if problems else 0)
PY
}

# ---- 2. each baseline: generate, score, check ---------------------------------------------------
for tag in "${TAGS[@]}"; do
  pred=$P/test.predictions.prompts.$tag.$M3.jsonl
  base=${pred%.jsonl}
  if [ -s "$pred.meta.json" ]; then
    log "$tag: generated already, not generated again"
  else
    if [ "$tag" = "$RERUN" ]; then
      stamp=$(date '+%Y%m%d-%H%M%S')
      log "$tag: RERUN after a machine failure: the attempt started at $(cat "$pred.started") has no meta file"
      for f in "$pred.started" "$pred.tmp" "$pred" "$P/test.$tag.3b.log" "$P/server-3b.test-$tag.log"; do
        keep_aside "$f" "$stamp"
      done
    fi
    start_server "$tag" || fail "$tag: llama-server did not start"
    date '+%F %T' > "$pred.started"
    log "$tag: generating -> $pred"
    PYTHONUNBUFFERED=1 uv run eth-nl2sql generate-sql --allow-test \
      --prompts "$PR/test.predictions.prompts.$tag.jsonl" --linking "$LK" --db "$DB" \
      --max-tokens 1024 --output "$pred" > "$P/test.$tag.3b.log" 2>&1 9>&- \
      || fail "$tag: generation failed, see $P/test.$tag.3b.log (cut off: find the cause)"
    stop_server
    log "$tag: generated"
  fi
  stop_server  # llama-server stopped: DuckDB gets the memory
  if [ -s "$base.ex.json" ]; then
    log "score: $base.ex.json exists"
  else
    stamp=$(date '+%Y%m%d-%H%M%S')  # an earlier scoring attempt that did not finish
    for f in "$base.ex.json" "$base.ex.log" "$base.ex-details.jsonl"; do keep_aside "$f" "$stamp"; done
    log "score: $tag"
    uv run eth-nl2sql evaluate-sql --allow-test --db "$DB" --gold "$B/test.jsonl" \
      --predictions "$pred" --linking "$LK" --manifest "$B/manifest.json" \
      --train-manifest data/train/manifest.json --report "$base.ex.json" \
      --details "$base.ex-details.jsonl" > "$base.ex.log" 2>&1 9>&- \
      || fail "score: $tag failed, see $base.ex.log"
  fi
  check_run "$tag" || fail "checks of $tag failed: a pipeline error? report it, do not rerun"
done

END=$(date +%s)
log "run ended: $(( (END - START) / 60 )) min; all three baselines generated, scored and checked"
