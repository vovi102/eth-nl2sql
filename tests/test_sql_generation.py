"""The generation loop with a fake model, and the client against a stub llama-server."""

from __future__ import annotations

import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from eth_nl2sql.cli import main
from eth_nl2sql.linking.linker import EntityLinker
from eth_nl2sql.linking.resources import load_resources
from eth_nl2sql.sql.evaluation import run_questions, score
from eth_nl2sql.sql.execution import SqlRunner
from eth_nl2sql.sql.generation import (
    ClientError,
    OpenAICompatibleClient,
    adapter_tag,
    generate,
    generate_one,
    messages_key,
    missing_placeholders,
    served_adapter,
    shared_prefix,
    summary,
)
from eth_nl2sql.sql.prompt import PromptBuilder, PromptOptions, load_schema

RIGHT = "```sql\nSELECT SUM(value) / 1e18 FROM transactions WHERE to_address IN {E1}\n```"
OWN_ADDRESS = (
    "```sql\nSELECT SUM(value) / 1e18 FROM transactions "
    "WHERE to_address IN ('0xdac17f958d2ee523a2206206994597c13d831ec7')\n```"
)
WRONG = "```sql\nSELECT SUM(nope) FROM transactions WHERE to_address IN {E1}\n```"


class FakeClient:
    """Replies in order; a token is a character of the messages."""

    def __init__(self, replies: list[str], *, n_ctx: int | None = None) -> None:
        self.replies = list(replies)
        self.calls: list[list[dict] | str] = []  # chats, and "prime" for a priming
        self.n_ctx = n_ctx
        self.max_tokens = 64

    def chat(self, messages: list[dict]) -> dict:
        self.calls.append(messages)
        return {"reply": self.replies.pop(0), "prompt_tokens": None, "completion_tokens": 7}

    def prompt_token_ids(self, messages: list[dict]) -> list[int]:
        return [ord(c) for m in messages for c in m["content"]]

    def prime(self, tokens: list[int]) -> None:
        self.calls.append("prime")

    def context_size(self) -> int | None:
        return self.n_ctx


@pytest.fixture
def linker(db: Path, knowledge_base_dir: Path) -> EntityLinker:
    return EntityLinker(load_resources(db, knowledge_base_dir))


@pytest.fixture
def case(db: Path, linker: EntityLinker):
    """A prompt of the fixture database, its linking record, and a runner."""
    record = linker.link("Swapper nhận bao nhiêu ETH?", "q1")
    prompt = PromptBuilder(linker, load_schema(db)).build(record)
    with SqlRunner(db, timeout=5) as runner:
        yield prompt, record, runner


def test_a_right_reply_is_asked_once(case, linker: EntityLinker) -> None:
    prompt, record, runner = case
    client = FakeClient([RIGHT])
    out = generate_one(prompt, client, runner, linker.placeholder_addresses(record))
    assert out["decision"] == "sql" and "{E1}" in out["sql"]
    assert [a["error_kind"] for a in out["attempts"]] == [None]
    assert client.calls == [prompt["messages"]]
    attempt = out["attempts"][0]
    assert attempt["reply"] == RIGHT and attempt["sql"] == out["sql"]
    assert attempt["prompt_tokens"] == len(client.prompt_token_ids(prompt["messages"]))


def test_a_failed_query_is_repaired_once(case, linker: EntityLinker) -> None:
    prompt, record, runner = case
    client = FakeClient([WRONG, RIGHT])
    out = generate_one(prompt, client, runner, linker.placeholder_addresses(record))
    assert [a["error_kind"] for a in out["attempts"]] == ["execution", None]
    assert out["sql"] == out["attempts"][1]["sql"]
    repair = client.calls[1]
    assert repair[:2] == prompt["messages"] and repair[2] == {"role": "assistant",
                                                              "content": WRONG}  # fmt: skip
    assert "nope" in repair[3]["content"]


def test_without_repair_a_failed_query_is_asked_once(case, linker: EntityLinker) -> None:
    prompt, record, runner = case
    addresses = linker.placeholder_addresses(record)
    for first in (WRONG, OWN_ADDRESS):
        client = FakeClient([first, RIGHT])
        out = generate_one(prompt, client, runner, addresses, max_attempts=1)
        assert len(client.calls) == 1 and out["sql"] == extract(first)
        assert [a["error_kind"] for a in out["attempts"]] in (["execution"],
                                                              ["missing_placeholder"])  # fmt: skip


def extract(reply: str) -> str:
    return reply.removeprefix("```sql\n").removesuffix("\n```")


def test_served_adapter(tmp_path: Path) -> None:
    adapter = tmp_path / "lora" / "1.5b-e1.gguf"
    one = [{"id": 0, "path": str(adapter), "scale": 0.0}]
    assert served_adapter(one, adapter) == one[0]
    relative = [{"id": 0, "path": "models/lora/1.5b-e1.gguf", "scale": 1.0}]
    assert served_adapter(relative, adapter) == relative[0]
    assert served_adapter([], None) is None and served_adapter(None, None) is None
    with pytest.raises(ClientError, match="name it with --adapter"):
        served_adapter(one, None)  # a run on an adapter at scale 0 is still named after it
    with pytest.raises(ClientError, match="cannot list"):
        served_adapter(None, adapter)
    with pytest.raises(ClientError, match="exactly"):
        served_adapter([{"id": 0, "path": str(tmp_path / "other.gguf"), "scale": 1.0}], adapter)
    with pytest.raises(ClientError, match="exactly"):
        served_adapter(one + [{"id": 1, "path": "x.gguf", "scale": 0.0}], adapter)
    assert adapter_tag(adapter, 1.0) == "1.5b-e1"
    assert adapter_tag(adapter, 0.0) == "1.5b-e1.scale0"
    assert adapter_tag(adapter, 0.5) == "1.5b-e1.scale0.5"


def test_no_sql_twice_gives_up(case, linker: EntityLinker) -> None:
    prompt, record, runner = case
    client = FakeClient(["I cannot answer.", "Sorry."])
    out = generate_one(prompt, client, runner, linker.placeholder_addresses(record))
    assert out["sql"] is None and len(client.calls) == 2
    assert [a["error_kind"] for a in out["attempts"]] == ["no_sql", "no_sql"]


def test_a_query_without_the_placeholder_is_repaired(case, linker: EntityLinker) -> None:
    prompt, record, runner = case
    addresses = linker.placeholder_addresses(record)
    client = FakeClient([OWN_ADDRESS, RIGHT])
    out = generate_one(prompt, client, runner, addresses)
    assert [a["error_kind"] for a in out["attempts"]] == ["missing_placeholder", None]
    assert "{E1}" in client.calls[1][3]["content"]
    # Without the check the query ran, so B8 has nothing to repair.
    client = FakeClient([OWN_ADDRESS])
    out = generate_one(prompt, client, runner, addresses, placeholder_check=False)
    assert [a["error_kind"] for a in out["attempts"]] == [None]


def test_missing_placeholders_only_counts_those_of_the_prompt() -> None:
    messages = [{"role": "system", "content": "a placeholder such as {E3}"},
                {"role": "user", "content": "{E1} = Swapper; {E2} = USDT"}]  # fmt: skip
    assert missing_placeholders("SELECT 1 WHERE a IN {E2}", messages) == ["E1"]
    literal = [{"role": "user", "content": "Swapper = ('0x00')"}]
    assert missing_placeholders("SELECT 1", literal) == []


@pytest.mark.parametrize("decision", ["nil", "unsupported"])
def test_an_abstention_never_calls_the_model(case, decision: str) -> None:
    _, _, runner = case
    client = FakeClient([])
    prompt = {"question_id": "q2", "decision": decision, "answer": "..."}
    out = generate_one(prompt, client, runner, {})
    assert out == {"question_id": "q2", "decision": decision, "sql": None, "attempts": []}
    assert client.calls == []


def test_a_prompt_longer_than_the_context_is_skipped(case, linker: EntityLinker) -> None:
    prompt, record, runner = case
    client = FakeClient([RIGHT], n_ctx=100)
    out = generate_one(prompt, client, runner, linker.placeholder_addresses(record), n_ctx=100)
    assert out["attempts"] == [] and out["skipped"].startswith("context:")
    assert client.calls == []


def test_a_repair_without_room_is_counted(case, linker: EntityLinker) -> None:
    prompt, record, runner = case
    n_ctx = len(FakeClient([]).prompt_token_ids(prompt["messages"])) + 64 + 1  # room for one reply
    client = FakeClient([WRONG, RIGHT], n_ctx=n_ctx)
    out = generate_one(prompt, client, runner, linker.placeholder_addresses(record), n_ctx=n_ctx)
    assert [a["error_kind"] for a in out["attempts"]] == ["execution"]
    assert out["repair_skipped"].startswith("context:") and "skipped" not in out
    stats = summary([out])
    assert stats["repair_skipped"] == 1 and stats["skipped"] == 0 and stats["repaired"] == 0


def test_generate_takes_the_addresses_of_the_linking_record(case, linker: EntityLinker) -> None:
    prompt, record, runner = case
    nil = {"question_id": "q2", "decision": "nil", "answer": "..."}
    client = FakeClient([WRONG, RIGHT])
    out = list(generate([prompt, nil], {"q1": record}, linker, runner, client))
    assert [p["question_id"] for p in out] == ["q1", "q2"]
    stats = summary(out)
    assert stats["decisions"] == {"sql": 1, "nil": 1}
    assert stats["repaired"] == 1 and stats["repair_ran"] == 1 and stats["repair_skipped"] == 0
    assert stats["first_attempt"] == {"execution": 1} and stats["final"] == {"ran": 1}


def test_the_prefix_is_primed_before_each_question_not_before_a_repair(
    case, linker: EntityLinker
) -> None:
    prompt, record, runner = case
    system = prompt["messages"][0]
    other = {**prompt, "question_id": "q3",
             "messages": [system, {"role": "user", "content": "Other?"}]}  # fmt: skip
    client = FakeClient([WRONG, RIGHT, RIGHT])
    prefix = shared_prefix(client, [prompt, {"decision": "nil"}, other])
    assert prefix == client.prompt_token_ids([system])
    linking = {"q1": record, "q3": record}
    list(generate([prompt, other], linking, linker, runner, client, prefix=prefix))
    shape = ["prime" if c == "prime" else len(c) for c in client.calls]
    assert shape == ["prime", "prime", 2, 4, "prime", 2]


def test_a_skipped_prediction_scores_wrong() -> None:
    gold = {"question_id": "q1", "mentions": [], "unsupported": [], "gold_sql": "SELECT 1"}
    assert score(gold, {"decision": "sql", "skipped": "context"}, None, None)["kind"] == "skipped"
    assert score(gold, None, None, None)["kind"] == "missing"


# ---- the client, against a stub of llama-server -------------------------------------------


class StubServer(BaseHTTPRequestHandler):
    requests: list[tuple[str, dict]] = []
    replies: list[str] = []
    adapters: list[dict] = []  # GET /lora-adapters

    def _send(self, body: dict | list) -> None:
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/props":
            self._send({"model_path": "/models/fake.gguf", "build_info": "b1-test",
                        "default_generation_settings": {"n_ctx": 8192}})  # fmt: skip
        elif self.path == "/lora-adapters":
            self._send(self.adapters)
        else:
            self._send({"data": [{"id": "fake.gguf"}]})

    def do_POST(self) -> None:  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.requests.append((self.path, body))
        if self.path == "/apply-template":
            text = "".join(m["content"] for m in body["messages"])
            self._send({"prompt": text})
        elif self.path == "/tokenize":
            self._send({"tokens": list(range(len(body["content"].split())))})
        elif self.path == "/completion":
            self._send({"content": "", "tokens_cached": len(body["prompt"])})
        else:
            reply = self.replies.pop(0)
            usage = {"prompt_tokens": 11, "completion_tokens": 5,
                     "prompt_tokens_details": {"cached_tokens": 3}}  # fmt: skip
            self._send({"choices": [{"message": {"content": reply}}], "usage": usage})

    def log_message(self, *args) -> None:
        pass


@pytest.fixture
def server():
    StubServer.requests, StubServer.replies, StubServer.adapters = [], [], []
    httpd = HTTPServer(("127.0.0.1", 0), StubServer)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def test_client_sends_greedy_requests(server: str) -> None:
    StubServer.replies = [RIGHT]
    client = OpenAICompatibleClient(server, max_tokens=99)
    messages = [{"role": "user", "content": "how many blocks"}]
    assert client.chat(messages) == {"reply": RIGHT, "prompt_tokens": 11, "cached_tokens": 3,
                                     "completion_tokens": 5}  # fmt: skip
    path, body = StubServer.requests[-1]
    assert path == "/v1/chat/completions"
    assert body == {"messages": messages, "temperature": 0.0, "max_tokens": 99, "seed": 0}
    assert client.prompt_tokens(messages) == 3
    client.prime([1, 2])
    assert StubServer.requests[-1] == (
        "/completion",
        {"prompt": [1, 2], "n_predict": 0, "cache_prompt": True},
    )
    assert client.context_size() == 8192
    assert client.server_info()["build_info"] == "b1-test"


def test_generate_sql_command(server: str, case, db: Path, knowledge_base_dir: Path,
                              tmp_path: Path) -> None:  # fmt: skip
    prompt, record, _ = case
    linking = tmp_path / "dev.linking.jsonl"
    linking.write_text(json.dumps(record, ensure_ascii=False) + "\n")
    nil = {"question_id": "q2", "decision": "nil", "answer": "..."}
    prompts = tmp_path / "dev.prompts.jsonl"
    prompts.write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in (prompt, nil)))
    meta = {"input": str(linking), "options": {"evidence": True}}
    (tmp_path / "dev.prompts.jsonl.meta.json").write_text(json.dumps(meta))
    out = tmp_path / "run.jsonl"
    StubServer.replies = [WRONG, RIGHT]
    argv = ["generate-sql", "--prompts", str(prompts), "--output", str(out), "--server", server,
            "--db", str(db), "--knowledge-base-dir", str(knowledge_base_dir)]  # fmt: skip
    assert main(argv) == 0
    lines = [json.loads(line) for line in out.read_text().splitlines()]
    assert [(p["question_id"], len(p["attempts"])) for p in lines] == [("q1", 2), ("q2", 0)]
    assert lines[0]["sql"].endswith("IN {E1}")
    run_meta = json.loads((tmp_path / "run.jsonl.meta.json").read_text())
    assert run_meta["model"] == "fake" and run_meta["model_sha256"] is None
    assert run_meta["linking"] == str(linking) and len(run_meta["prompts_sha256"]) == 64
    assert run_meta["generation"]["temperature"] == 0.0
    assert run_meta["generation"]["placeholder_check"] is True
    assert run_meta["generation"]["fixed_prefix_tokens"] > 0
    assert [path for path, _ in StubServer.requests].count("/completion") == 2  # run, q1
    assert run_meta["summary"]["repair_ran"] == 1


def _prompt_file(tmp_path: Path, case) -> Path:
    prompt, record, _ = case
    linking = tmp_path / "dev.linking.jsonl"
    linking.write_text(json.dumps(record, ensure_ascii=False) + "\n")
    prompts = tmp_path / "dev.prompts.jsonl"
    prompts.write_text(json.dumps(prompt, ensure_ascii=False) + "\n")
    meta = {"input": str(linking), "options": {"evidence": True}}
    (tmp_path / "dev.prompts.jsonl.meta.json").write_text(json.dumps(meta))
    return prompts


def test_generate_sql_with_an_adapter_and_no_repair(
    server: str, case, db: Path, knowledge_base_dir: Path, tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # fmt: skip
    prompts = _prompt_file(tmp_path, case)
    adapter = tmp_path / "lora" / "1.5b-e2.gguf"
    adapter.parent.mkdir()
    adapter.write_bytes(b"GGUF adapter")
    StubServer.adapters = [{"id": 0, "path": str(adapter), "scale": 0.0}]
    StubServer.replies = [WRONG, RIGHT]
    monkeypatch.chdir(tmp_path)  # the default output goes to data/predictions/
    argv = ["generate-sql", "--prompts", str(prompts), "--server", server, "--db", str(db),
            "--knowledge-base-dir", str(knowledge_base_dir), "--adapter", str(adapter),
            "--no-repair"]  # fmt: skip
    assert main(argv) == 0
    out = tmp_path / "data/predictions/dev.prompts.fake.1.5b-e2.scale0.jsonl"
    lines = [json.loads(line) for line in out.read_text().splitlines()]
    assert [len(p["attempts"]) for p in lines] == [1]  # the failed query is not repaired
    meta = json.loads(out.with_name(out.name + ".meta.json").read_text())
    assert meta["adapter"]["scale"] == 0.0 and meta["adapter"]["path"] == str(adapter)
    assert meta["adapter"]["sha256"] == hashlib.sha256(b"GGUF adapter").hexdigest()
    assert meta["server"]["lora_adapters"] == StubServer.adapters
    assert meta["generation"]["max_attempts"] == 1


def test_generate_sql_refuses_an_adapter_it_is_not_told_about(
    server: str, case, db: Path, knowledge_base_dir: Path, tmp_path: Path
) -> None:
    prompts = _prompt_file(tmp_path, case)
    StubServer.adapters = [{"id": 0, "path": "/models/lora/1.5b-e1.gguf", "scale": 1.0}]
    base = ["generate-sql", "--prompts", str(prompts), "--output", str(tmp_path / "run.jsonl"),
            "--server", server, "--db", str(db),
            "--knowledge-base-dir", str(knowledge_base_dir)]  # fmt: skip
    assert main(base) == 1  # the server applies an adapter the run is not named after
    assert main([*base, "--adapter", str(tmp_path / "1.5b-e2.gguf")]) == 1
    assert not (tmp_path / "run.jsonl").exists()


def _replies_file(tmp_path: Path, prompt: dict, reply: str) -> Path:
    """What `train_lora.py generate` writes on Kaggle (S7, phase2-plan.md §5.4)."""
    replies = tmp_path / "replies.qwen2.5-coder-3b-instruct-fp16.3b-e2.jsonl"
    row = {"question_id": prompt["question_id"],
           "messages_sha256": messages_key(prompt["messages"]), "reply": reply,
           "prompt_tokens": 4321, "completion_tokens": 30, "finish": "stop",
           "seconds": 5.5}  # fmt: skip
    replies.write_text(json.dumps(row, ensure_ascii=False) + "\n")
    meta = {"model": "qwen2.5-coder-3b-instruct-fp16.3b-e2",
            "generation": {"temperature": 0.0, "do_sample": False, "max_new_tokens": 512,
                           "backend": "transformers 5.22.1, float16"}}  # fmt: skip
    (tmp_path / (replies.name + ".meta.json")).write_text(json.dumps(meta))
    return replies


def test_generate_sql_plays_back_replies_through_b8(
    case, db: Path, knowledge_base_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    prompt, _, _ = case
    prompts = _prompt_file(tmp_path, case)
    replies = _replies_file(tmp_path, prompt, WRONG)
    monkeypatch.chdir(tmp_path)  # the default output goes to data/predictions/
    argv = ["generate-sql", "--prompts", str(prompts), "--db", str(db),
            "--knowledge-base-dir", str(knowledge_base_dir), "--replies", str(replies)]  # fmt: skip
    assert main(argv) == 1  # a replay cannot repair
    assert main([*argv, "--no-repair"]) == 0
    out = tmp_path / "data/predictions/dev.prompts.qwen2.5-coder-3b-instruct-fp16.3b-e2.jsonl"
    [line] = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(line["attempts"]) == 1 and line["attempts"][0]["reply"] == WRONG
    assert line["attempts"][0]["error_kind"] == "execution"  # B8 ran the query
    assert line["attempts"][0]["prompt_tokens"] == 4321
    meta = json.loads(out.with_name(out.name + ".meta.json").read_text())
    assert meta["model"] == "qwen2.5-coder-3b-instruct-fp16.3b-e2" and meta["adapter"] is None
    assert meta["server"]["replies"]["sha256"] == hashlib.sha256(replies.read_bytes()).hexdigest()
    assert meta["generation"]["backend"].startswith("transformers")
    assert meta["generation"]["max_attempts"] == 1


def test_a_replay_must_answer_exactly_the_sql_prompts(
    case, db: Path, knowledge_base_dir: Path, tmp_path: Path
) -> None:
    prompt, _, _ = case
    prompts = _prompt_file(tmp_path, case)
    other = {**prompt, "messages": [*prompt["messages"][:-1], {"role": "user", "content": "?"}]}
    replies = _replies_file(tmp_path, other, RIGHT)
    argv = ["generate-sql", "--prompts", str(prompts), "--output", str(tmp_path / "run.jsonl"),
            "--db", str(db), "--knowledge-base-dir", str(knowledge_base_dir),
            "--replies", str(replies), "--no-repair"]  # fmt: skip
    assert main(argv) == 1
    assert not (tmp_path / "run.jsonl").exists()


def test_the_kaggle_script_keys_prompts_the_same_way() -> None:
    """train_lora.py (Kaggle) and ReplayClient must agree on the key of a prompt."""
    import importlib.util

    path = Path(__file__).resolve().parents[1] / "kaggle/phase2-train/train_lora.py"
    spec = importlib.util.spec_from_file_location("train_lora", path)
    train_lora = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(train_lora)
    messages = [{"role": "system", "content": "Bạn là trợ lý SQL."},
                {"role": "user", "content": "Ví {E1} nhận bao nhiêu ETH? ✓"}]  # fmt: skip
    assert train_lora.messages_key(messages) == messages_key(messages)


# ---- baselines without entity linking -------------------------------------------------------

PLAIN = "```sql\nSELECT SUM(value) / 1e18 FROM transactions\n```"


@pytest.fixture
def baseline(db: Path, linker: EntityLinker):
    """The A1 prompt of the case's question, its record, and a runner."""
    record = linker.link("Swapper nhận bao nhiêu ETH?", "q1")
    prompt = PromptBuilder(linker, load_schema(db)).build(record, PromptOptions(entities="none"))
    with SqlRunner(db, timeout=5) as runner:
        yield prompt, record, runner


def test_a_baseline_query_gets_no_placeholder_addresses(baseline, linker: EntityLinker) -> None:
    prompt, record, runner = baseline
    client = FakeClient([RIGHT, PLAIN])
    (out,) = generate([prompt], {"q1": record}, linker, runner, client, linked=False)
    assert [a["error_kind"] for a in out["attempts"]] == ["unknown_placeholder", None]
    assert out["sql"] == "SELECT SUM(value) / 1e18 FROM transactions"


def test_a_baseline_prediction_is_scored_without_placeholder_addresses(
    case, linker: EntityLinker
) -> None:
    _, record, runner = case
    gold = record | {"gold_sql": "SELECT SUM(value) / 1e18 FROM transactions WHERE "
                                 "to_address IN {E1}"}  # fmt: skip
    prediction = {"question_id": "q1", "decision": "sql", "sql": gold["gold_sql"]}
    (linked,) = run_questions([gold], [prediction], [record], linker, runner)
    assert linked["kind"] == "correct"
    (unlinked,) = run_questions([gold], [prediction], [record], linker, runner, linked=False)
    assert unlinked["kind"] == "unknown_placeholder" and not unlinked["correct"]


def test_baseline_commands_read_the_prompt_options(
    server: str, baseline, db: Path, knowledge_base_dir: Path, tmp_path: Path
) -> None:
    """generate-sql reads `entities` from the prompt meta file, evaluate-sql from the run's."""
    prompt, record, _ = baseline
    linking = tmp_path / "dev.linking.jsonl"
    linking.write_text(json.dumps(record, ensure_ascii=False) + "\n")
    prompts = tmp_path / "dev.prompts.jsonl"
    prompts.write_text(json.dumps(prompt, ensure_ascii=False) + "\n")
    meta = {"input": str(linking), "options": {"evidence": True, "entities": "none"}}
    (tmp_path / "dev.prompts.jsonl.meta.json").write_text(json.dumps(meta))
    out = tmp_path / "run.jsonl"
    StubServer.replies = [RIGHT, RIGHT]  # {E1} twice: no addresses for it, twice
    common = ["--db", str(db), "--knowledge-base-dir", str(knowledge_base_dir)]
    argv = ["generate-sql", "--prompts", str(prompts), "--output", str(out), "--server", server]
    assert main(argv + common) == 0
    (line,) = [json.loads(x) for x in out.read_text().splitlines()]
    assert [a["error_kind"] for a in line["attempts"]] == ["unknown_placeholder"] * 2
    run_meta = json.loads((tmp_path / "run.jsonl.meta.json").read_text())
    assert run_meta["prompt_options"]["entities"] == "none"

    gold = tmp_path / "gold.jsonl"
    gold.write_text(json.dumps(record | {"gold_sql": line["sql"]}, ensure_ascii=False) + "\n")
    details = tmp_path / "details.jsonl"
    argv = ["evaluate-sql", "--gold", str(gold), "--predictions", str(out), "--linking",
            str(linking), "--details", str(details)]  # fmt: skip
    assert main(argv + common) == 0
    assert json.loads(details.read_text())["kind"] == "unknown_placeholder"
    run_meta["prompt_options"]["entities"] = "linked"  # the same query, with linking: correct
    (tmp_path / "run.jsonl.meta.json").write_text(json.dumps(run_meta))
    assert main(argv + common) == 0
    assert json.loads(details.read_text())["kind"] == "correct"


def test_evaluate_sql_needs_the_run_meta(baseline, db: Path, knowledge_base_dir: Path,
                                         tmp_path: Path) -> None:  # fmt: skip
    """Without the meta file of the run, evaluate-sql cannot tell a baseline: it refuses."""
    _, record, _ = baseline
    linking = tmp_path / "dev.linking.jsonl"
    linking.write_text(json.dumps(record, ensure_ascii=False) + "\n")
    gold = tmp_path / "gold.jsonl"
    gold.write_text(json.dumps(record | {"gold_sql": "SELECT 1"}, ensure_ascii=False) + "\n")
    predictions = tmp_path / "run.jsonl"
    predictions.write_text(json.dumps({"question_id": "q1", "decision": "sql",
                                       "sql": "SELECT 1"}) + "\n")  # fmt: skip
    argv = ["evaluate-sql", "--gold", str(gold), "--predictions", str(predictions),
            "--linking", str(linking), "--db", str(db),
            "--knowledge-base-dir", str(knowledge_base_dir)]  # fmt: skip
    assert main(argv) == 2
    meta = {"prompt_options": {"entities": "none"}}
    (tmp_path / "run.jsonl.meta.json").write_text(json.dumps(meta))
    report = tmp_path / "ex.json"
    assert main([*argv, "--report", str(report)]) == 0
    assert json.loads(report.read_text())["placeholder_addresses"].startswith("none")
