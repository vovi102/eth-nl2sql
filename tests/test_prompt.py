"""Prompts (B6/B7) on the tiny fixture database, and against the dev gold on the real one."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from conftest import ALICE, BOB, FAKE, OTHER, ROUTER, TOKEN, with_second_dex

from eth_nl2sql.linking.linker import EntityLinker
from eth_nl2sql.linking.resources import load_resources
from eth_nl2sql.sql.evaluation import expected_decision
from eth_nl2sql.sql.prompt import PromptBuilder, PromptOptions, load_schema

REAL_DB = Path(__file__).parent.parent / "data/db/ethereum.duckdb"
REAL_KNOWLEDGE_BASE = Path(__file__).parent.parent / "data/entity_knowledge_base"
DEV = Path(__file__).parent.parent / "data/benchmark/dev.jsonl"


@pytest.fixture
def builder(db: Path, knowledge_base_dir: Path) -> PromptBuilder:
    return PromptBuilder(EntityLinker(load_resources(db, knowledge_base_dir)), load_schema(db))


def user_part(prompt: dict, title: str) -> str:
    user = prompt["messages"][1]["content"]
    return user.split(f"### {title}\n", 1)[1].split("\n\n###", 1)[0]


def test_prompt_with_evidence_and_placeholders(builder: PromptBuilder) -> None:
    record = builder.linker.link("Swapper nhận bao nhiêu ETH?", "q1")
    prompt = builder.build(record)
    assert prompt["decision"] == "sql" and prompt["question_id"] == "q1"
    system, user = (m["content"] for m in prompt["messages"])
    assert "{E1} exactly" in system
    assert user.count("CREATE TABLE") == 6 and prompt["tables"][0] == "blocks"
    assert "BigQuery says: transactions.value." in user
    assert user_part(prompt, "Evidence").splitlines() == [
        "-- Table: transactions",
        '-- "Swapper": {E1} = all 1 addresses of Swapper (protocol; dex)',
        '-- "nhận": to_address IN {E1} (from_address is the sender)',
        '-- "bao nhiêu ETH": value / 1e18 (unit: ETH)',
        "-- No time range: use all rows (the data holds September 2026 only).",
    ]
    assert user.endswith("### Question\nSwapper nhận bao nhiêu ETH?")
    assert prompt["chars"] == len(system) + len(user)


def test_linked_schema_keeps_the_main_table(builder: PromptBuilder) -> None:
    record = builder.linker.link("Swapper nhận bao nhiêu ETH?")
    prompt = builder.build(record, PromptOptions(schema="linked"))
    assert prompt["tables"] == ["transactions"]
    assert prompt["messages"][1]["content"].count("CREATE TABLE") == 1


def test_literal_ablation_writes_the_addresses(builder: PromptBuilder) -> None:
    record = builder.linker.link("Swapper nhận bao nhiêu ETH?")
    prompt = builder.build(record, PromptOptions(placeholders=False))
    evidence = user_part(prompt, "Evidence")
    assert "{E1}" not in evidence and f"to_address IN ('{ROUTER}')" in evidence
    assert "{E1}" not in prompt["messages"][0]["content"]


def test_without_linking_there_is_no_evidence_and_no_abstention(builder: PromptBuilder) -> None:
    record = builder.linker.link("Số dư của Swapper là bao nhiêu?")
    assert builder.build(record)["decision"] == "unsupported"
    prompt = builder.build(record, PromptOptions(evidence=False))
    assert prompt["decision"] == "sql"
    assert "### Evidence" not in prompt["messages"][1]["content"]


def test_nil_mention_abstains(builder: PromptBuilder) -> None:
    prompt = builder.build(builder.linker.link("Bybit nhận bao nhiêu ETH?"))
    assert (prompt["decision"], prompt["answer"]) == ("nil", "Unknown name: Bybit.")
    assert "messages" not in prompt


def token_record() -> dict:
    """A gold record (oracle linking): the token fixes the table and its decimals."""
    record = {
        "question": f"Lượng USDT {ALICE} nhận ngày 1/9?",
        "mentions": [
            {"span": [6, 10], "text": "USDT", "type": "token", "target": TOKEN,
             "placeholder": "E1"},
            {"span": [11, 53], "text": ALICE, "type": "literal_address", "target": ALICE},
        ],
        "properties": [
            {"sense_id": "token_amount", "span": [0, 10], "text": "Lượng USDT", "implicit": False},
            {"sense_id": "received_by", "span": [54, 58], "text": "nhận", "implicit": False},
        ],
        "time": {"start": "2026-09-01T00:00:00", "end": "2026-09-02T00:00:00",
                 "span": [59, 67], "text": "ngày 1/9"},
        "unsupported": [], "warnings": [],
    }  # fmt: skip
    return record


def test_token_evidence(builder: PromptBuilder) -> None:
    lines = builder.evidence(token_record())
    assert lines == [
        "-- Table: token_transfers",
        '-- "USDT": {E1} = the contract of the token Tether USD (USDT), decimals 6',
        f'-- "{ALICE}": an address typed in the question, used as a literal',
        '-- "Lượng USDT": CAST(value AS DECIMAL(38,0)) / 1e6',
        f"-- \"nhận\": to_address = '{ALICE}' (from_address is the sender)",
        "-- \"ngày 1/9\": block_timestamp >= TIMESTAMP '2026-09-01 00:00:00' "
        "AND block_timestamp < TIMESTAMP '2026-09-02 00:00:00'",
    ]


def test_schema_mode_is_checked() -> None:
    with pytest.raises(ValueError):
        PromptOptions(schema="some")


def class_line(builder: PromptBuilder, question: str) -> str:
    prompt = builder.build(builder.linker.link(question))
    (line,) = [x for x in user_part(prompt, "Evidence").splitlines() if "of the class" in x]
    return line


@pytest.mark.parametrize(
    ("rule", "question", "line"),
    [
        # the text of the September experiments: all of a one-month database
        ("data", "Top 1 DEX received how much ETH on September 2?",
         '-- "Top 1 DEX": {E1} = the 1 addresses of the top 1 members of the class '
         '"decentralized exchange" by calls in September (N = 1 as asked): Swapper'),
        ("question", "Top 1 DEX received how much ETH on September 2?",
         '-- "Top 1 DEX": {E1} = the 1 addresses of the top 1 members of the class '
         '"decentralized exchange" by calls from 2026-09-02 to 2026-09-02 (N = 1 as asked): Other'),
        ("question", "Top 1 DEX received how much ETH?",
         '-- "Top 1 DEX": {E1} = the 1 addresses of the top 1 members of the class '
         '"decentralized exchange" by calls in September (N = 1 as asked): Swapper'),
    ],
)  # fmt: skip
def test_class_evidence_says_how_members_were_ranked(
    db: Path, knowledge_base_dir: Path, rule: str, question: str, line: str
) -> None:
    linker = with_second_dex(EntityLinker(load_resources(db, knowledge_base_dir), class_rank=rule))
    assert class_line(PromptBuilder(linker, load_schema(db)), question) == line


def test_prompt_names_the_months_of_the_data(builder: PromptBuilder) -> None:
    prompt = builder.build(builder.linker.link("Swapper nhận bao nhiêu ETH ngày 2/9?"))
    system = prompt["messages"][0]["content"]
    assert system.startswith(
        "You write one DuckDB SQL query that answers a question about Ethereum mainnet data of "
        "September 2026.\nRules:"
    )
    # a period that crosses into a month the data lacks
    builder.period = "September–October 2026"
    record = builder.linker.link("Swapper nhận bao nhiêu ETH?")
    assert user_part(builder.build(record), "Evidence").splitlines()[-1] == (
        "-- No time range: use all rows (the data holds September–October 2026 only)."
    )


@pytest.mark.parametrize(
    ("question", "answer"),
    [
        ("Swapper nhận bao nhiêu ETH trong tháng 10?",
         "The data holds September 2026 only; this time range has no rows."),
        ("Swapper nhận bao nhiêu ETH trong năm 2024?",
         "The data holds September 2026 only; this time range has no rows."),
        ("Hôm nay thời tiết thế nào?",
         "Nothing in the question was recognized: no name, property or time."),
    ],
)  # fmt: skip
def test_what_the_data_cannot_hold_abstains(
    builder: PromptBuilder, question: str, answer: str
) -> None:
    record = builder.linker.link(question)
    assert builder.build(record) == {
        "question_id": None, "question": question, "decision": "unsupported", "answer": answer,
    }  # fmt: skip
    # a gold record never expects "nothing recognized": that is the linker failing
    assert expected_decision(record) == ("sql" if answer.startswith("Nothing") else "unsupported")
    # a time range partly in the data is still answered, with a warning
    partly = builder.build(builder.linker.link("Swapper nhận bao nhiêu ETH từ 2/9 đến 4/9?"))
    assert partly["decision"] == "sql"


def test_block_questions_use_the_timestamp_column(builder: PromptBuilder) -> None:
    record = builder.linker.link("Mỗi ngày từ 1/9 đến 2/9 có bao nhiêu block?")
    assert user_part(builder.build(record), "Evidence").splitlines() == [
        "-- Table: blocks",
        '-- "Mỗi ngày": CAST(timestamp AS DATE)',
        '-- "bao nhiêu block": COUNT(*)',
        "-- \"từ 1/9 đến 2/9\": timestamp >= TIMESTAMP '2026-09-01 00:00:00' "
        "AND timestamp < TIMESTAMP '2026-09-03 00:00:00'",
    ]
    # a day of other tables keeps block_timestamp
    record = builder.linker.link("Swapper nhận bao nhiêu ETH mỗi ngày?")
    assert '-- "mỗi ngày": CAST(block_timestamp AS DATE)' in user_part(
        builder.build(record), "Evidence"
    )
    # no table, or transactions, but the question is about blocks and names nothing
    for question, column in [
        ("Block nào lớn nhất ngày 2/9?", "timestamp"),
        ("Khối lượng ETH Swapper nhận ngày 2/9?", "block_timestamp"),  # volume, not blocks
        ("Swapper nhận bao nhiêu ETH ngày 2/9 trong các block?", "block_timestamp"),  # a name
    ]:
        last = user_part(builder.build(builder.linker.link(question)), "Evidence").splitlines()[-1]
        assert last.startswith(f'-- "ngày 2/9": {column} >= ')


def test_several_tokens_share_one_placeholder(builder: PromptBuilder) -> None:
    """ "Tether USD và Fake Coin": {E3} stands for both (the model drops the parentheses of an
    OR), one row per token, and each token's own {E1} only for decimals that differ."""
    res = builder.linker.resources
    res.tokens[FAKE] = res.tokens[TOKEN] | {
        "address": FAKE,
        "symbol": "FAKE",
        "name": "Fake Coin",
        "decimals": 18,
    }
    res.senses["of_token"] = {
        "sense_id": "of_token",
        "kind": "filter",
        "applies_to": "token",
        "table_name": ["token_transfers"],
        "expression": "token_address IN {E}",
        "unit": None,
        "evidence_hint": None,
    }
    record = token_record()
    record["mentions"] = [
        {"span": [6, 10], "text": "USDT", "type": "token", "target": TOKEN, "placeholder": "E1"},
        {"span": [14, 18], "text": "FAKE", "type": "token", "target": FAKE, "placeholder": "E2"},
    ]
    record["properties"] = [
        {"sense_id": "token_amount", "span": [0, 5], "text": "Lượng", "implicit": False},
        {"sense_id": "of_token", "span": None, "text": None, "implicit": True},
    ]  # fmt: skip
    assert builder.linker.placeholder_addresses(record) == {
        "E1": [TOKEN], "E2": [FAKE], "E3": sorted([TOKEN, FAKE]),
    }  # fmt: skip
    assert builder.evidence(record)[1:6] == [
        '-- "USDT": {E1} = the contract of the token Tether USD (USDT), decimals 6, part of {E3}',
        '-- "FAKE": {E2} = the contract of the token Fake Coin (FAKE), decimals 18, part of {E3}',
        '-- "Lượng": CAST(value AS DECIMAL(38,0)) / '
        "(CASE WHEN token_address IN {E1} THEN 1e6 WHEN token_address IN {E2} THEN 1e18 END)",
        "-- (implied: only transfers of that token) token_address IN {E3}",
        "-- Several tokens: SELECT token_address and GROUP BY token_address too, one row per token",
    ]
    res.tokens[FAKE]["decimals"] = 6  # the same decimals: one number, no {E1} to use
    lines = builder.evidence(record)
    assert lines[1] == (
        '-- "USDT": the contract of the token Tether USD (USDT), decimals 6, part of {E3}'
    )
    assert lines[3] == '-- "Lượng": CAST(value AS DECIMAL(38,0)) / 1e6'
    assert not re.search(r"\{E[12]\}", "\n".join(lines))


def test_several_addresses_are_all_bound(builder: PromptBuilder) -> None:
    record = token_record()
    record["mentions"] = [
        {"span": [0, 42], "text": ALICE, "type": "literal_address", "target": ALICE},
        {"span": [46, 88], "text": BOB, "type": "literal_address", "target": BOB},
    ]
    record["properties"] = [
        {"sense_id": "received_by", "span": [89, 93], "text": "nhận", "implicit": False},
    ]  # fmt: skip
    assert builder.evidence(record)[2] == (
        f"-- \"nhận\": to_address IN ('{ALICE}', '{BOB}') (from_address is the sender)"
    )
    # two entities: {E3} stands for the addresses of both
    with_second_dex(builder.linker)
    record["mentions"] = [
        {"span": [0, 7], "text": "Swapper", "type": "entity", "target": "swapper",
         "placeholder": "E1"},
        {"span": [11, 16], "text": "Other", "type": "entity", "target": "other",
         "placeholder": "E2"},
    ]  # fmt: skip
    assert builder.linker.placeholder_addresses(record)["E3"] == sorted([ROUTER, OTHER])
    lines = builder.evidence(record)
    assert lines[0] == '-- "Swapper": all 1 addresses of Swapper (protocol; dex), part of {E3}'
    assert '-- "nhận": to_address IN {E3} (from_address is the sender)' in lines


@pytest.mark.parametrize(
    ("question", "line"),
    [
        ("5 ví nhận nhiều ETH nhất ngày 1/9?",
         '-- "nhận": no address is named: one row per to_address, GROUP BY to_address'),
        ("Which wallets nhận the most ETH?",
         '-- "nhận": no address is named: one row per to_address, GROUP BY to_address'),
        ("Ví nhận bao nhiêu ETH ngày 1/9?",
         '-- "nhận": no address is named: no filter on to_address'),
        ("Ví nhận ít nhất 1 ETH ngày 1/9?",  # a lower bound, not a ranking
         '-- "nhận": no address is named: no filter on to_address'),
    ],
)  # fmt: skip
def test_an_address_filter_without_an_address(
    builder: PromptBuilder, question: str, line: str
) -> None:
    """No {E} is left for the model to copy: a ranking groups by the column, else no filter."""
    record = builder.linker.link(question)
    assert not record["mentions"]
    evidence = user_part(builder.build(record), "Evidence")
    assert line in evidence.splitlines() and "{E}" not in evidence


# ---- the real database --------------------------------------------------------------------


@pytest.mark.skipif(
    not (REAL_DB.is_file() and DEV.is_file()), reason="needs data/db/ethereum.duckdb"
)
def test_dev_gold_predicates_are_in_the_evidence() -> None:
    """Every WHERE predicate of a dev gold query is written, verbatim, in its evidence."""
    builder = PromptBuilder(
        EntityLinker(load_resources(REAL_DB, REAL_KNOWLEDGE_BASE)), load_schema(REAL_DB)
    )
    for line in DEV.read_text(encoding="utf-8").splitlines():
        gold = json.loads(line)
        prompt = builder.build(gold)
        if gold["gold_sql"] is None:
            assert prompt["decision"] in ("nil", "unsupported")
            continue
        evidence = "\n".join(builder.evidence(gold))
        where = re.split(r"\bWHERE\b", gold["gold_sql"])[1:]
        clause = re.split(r"\b(?:GROUP|ORDER) BY\b", where[0])[0] if where else ""
        for predicate in filter(None, (p.strip() for p in clause.split(" AND "))):
            assert predicate in evidence, (gold["question_id"], predicate)
