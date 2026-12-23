"""Prompts (B6/B7) on the tiny fixture database, and against the dev gold on the real one."""

from __future__ import annotations

import json
import re
from pathlib import Path

import duckdb
import pytest
from conftest import ALICE, BOB, FAKE, OTHER, ROUTER, TOKEN, with_second_dex

from eth_nl2sql.knowledge.entities import normalize_alias
from eth_nl2sql.linking.linker import EntityLinker
from eth_nl2sql.linking.resources import load_resources
from eth_nl2sql.sql import prompt as prompt_module
from eth_nl2sql.sql.evaluation import expected_decision
from eth_nl2sql.sql.execution import SqlRunner
from eth_nl2sql.sql.prompt import PromptBuilder, PromptOptions, load_kb_schema, load_schema

REAL_DB = Path(__file__).parent.parent / "data/db/ethereum.duckdb"
REAL_KNOWLEDGE_BASE = Path(__file__).parent.parent / "data/entity_knowledge_base"
DEV = Path(__file__).parent.parent / "data/benchmark/dev.jsonl"
REAL_MULTI_DB = Path(__file__).parent.parent / "data/db/ethereum_2026-09_2026-10.duckdb"
DEV_MULTI = Path(__file__).parent.parent / "data/benchmark-multi/dev.jsonl"
BENCHMARKS = [
    Path(__file__).parent.parent / f"data/{d}/{s}.jsonl"
    for d in ("benchmark", "benchmark-multi")
    for s in ("dev", "test")
]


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


# ---- baselines without entity linking: A1 (entities="none"), A2 (entities="kb-tables") ---------


def test_a1_writes_names_instead_of_placeholders(builder: PromptBuilder) -> None:
    record = builder.linker.link("Swapper nhận bao nhiêu ETH?", "q1")
    prompt = builder.build(record, PromptOptions(entities="none"))
    assert prompt["decision"] == "sql"
    system, user = (m["content"] for m in prompt["messages"])
    assert "{E1}" not in system and "Never filter tokens" not in system
    assert '<addresses of "...">' in system and "link." not in system
    assert user.count("CREATE TABLE") == 6 and "link." not in user
    assert user_part(prompt, "Evidence").splitlines() == [
        "-- Table: transactions",
        '-- "nhận": to_address IN <addresses of "Swapper"> (from_address is the sender)',
        '-- "bao nhiêu ETH": value / 1e18 (unit: ETH)',
        "-- No time range: use all rows (the data holds September 2026 only).",
    ]


def test_a1_token_keeps_the_typed_address_and_hides_the_decimals(builder: PromptBuilder) -> None:
    assert builder.evidence(token_record(), linked=False) == [
        "-- Table: token_transfers",
        f'-- "{ALICE}": an address typed in the question, used as a literal',
        '-- "Lượng USDT": CAST(value AS DECIMAL(38,0)) / POWER(10, <decimals of "USDT">)',
        f"-- \"nhận\": to_address = '{ALICE}' (from_address is the sender)",
        "-- \"ngày 1/9\": block_timestamp >= TIMESTAMP '2026-09-01 00:00:00' "
        "AND block_timestamp < TIMESTAMP '2026-09-02 00:00:00'",
    ]


def two_tokens(builder: PromptBuilder) -> dict:
    res = builder.linker.resources
    res.tokens[FAKE] = res.tokens[TOKEN] | {"address": FAKE, "symbol": "FAKE", "name": "Fake"}
    res.senses["of_token"] = {
        "sense_id": "of_token", "kind": "filter", "applies_to": "token",
        "table_name": ["token_transfers"], "expression": "token_address IN {E}", "unit": None,
        "evidence_hint": None,
    }  # fmt: skip
    record = token_record()
    record["mentions"] = [
        {"span": [6, 10], "text": "USDT", "type": "token", "target": TOKEN, "placeholder": "E1"},
        {"span": [14, 18], "text": "FAKE", "type": "token", "target": FAKE, "placeholder": "E2"},
    ]
    record["properties"] = [
        {"sense_id": "token_amount", "span": [0, 5], "text": "Lượng", "implicit": False},
        {"sense_id": "of_token", "span": None, "text": None, "implicit": True},
    ]  # fmt: skip
    return record


def test_a1_several_tokens(builder: PromptBuilder) -> None:
    """The merged placeholder names both; the decimals are a CASE even when they agree."""
    lines = builder.evidence(two_tokens(builder), linked=False)
    assert lines[1:4] == [
        '-- "Lượng": CAST(value AS DECIMAL(38,0)) / (CASE WHEN token_address IN '
        '<addresses of "USDT"> THEN POWER(10, <decimals of "USDT">) WHEN token_address IN '
        '<addresses of "FAKE"> THEN POWER(10, <decimals of "FAKE">) END)',
        '-- (implied: only transfers of that token) token_address IN <addresses of "USDT" and '
        '"FAKE">',
        "-- Several tokens: SELECT token_address and GROUP BY token_address too, one row per token",
    ]
    assert not re.search(r"\{E\d+\}|decimals 6|Tether|1e<", "\n".join(lines))


def test_a1_class_keeps_the_ranking_convention(db: Path, knowledge_base_dir: Path) -> None:
    linker = EntityLinker(load_resources(db, knowledge_base_dir), class_rank="data")
    builder = PromptBuilder(linker, load_schema(db))
    prompt = builder.build(linker.link("Top 1 DEX nhận bao nhiêu ETH ngày 2/9?"),
                           PromptOptions(entities="none"))  # fmt: skip
    evidence = user_part(prompt, "Evidence")
    assert ('to_address IN <addresses of the top member of "Top 1 DEX" by calls in '
            "September>") in evidence, evidence  # fmt: skip
    assert "Swapper" not in evidence and "decentralized exchange" not in evidence


def test_a1_a_nil_name_is_a_name(builder: PromptBuilder) -> None:
    record = builder.linker.link("Bybit nhận bao nhiêu ETH?")
    prompt = builder.build(record, PromptOptions(entities="none"))
    assert prompt["decision"] == "sql"
    lines = user_part(prompt, "Evidence").splitlines()
    assert '-- "Bybit": a name in the question' in lines
    assert '-- "nhận": to_address IN <addresses of "Bybit"> (from_address is the sender)' in lines


def test_a1_a_nil_name_beside_linked_names_stays_apart(builder: PromptBuilder) -> None:
    """A NIL name gets its own line, joins no merged placeholder, and fills no filter that a
    linked name fills; numbering stays clear of the merged placeholder."""
    with_second_dex(builder.linker)
    record = token_record()
    record["mentions"] = [
        {"span": [0, 7], "text": "Swapper", "type": "entity", "target": "swapper",
         "placeholder": "E1"},
        {"span": [11, 16], "text": "Other", "type": "entity", "target": "other",
         "placeholder": "E2"},
        {"span": [20, 25], "text": "Bybit", "type": "nil", "target": None},
    ]  # fmt: skip
    record["properties"] = [
        {"sense_id": "received_by", "span": [26, 30], "text": "nhận", "implicit": False},
    ]  # fmt: skip
    lines = builder.evidence(record, linked=False)
    assert lines[:2] == [
        '-- "Bybit": a name in the question',
        '-- "nhận": to_address IN <addresses of "Swapper" and "Other"> '
        "(from_address is the sender)",
    ]
    assert not re.search(r"\{E\d+\}", "\n".join(lines))


def test_a1_a_nil_name_is_no_token(builder: PromptBuilder) -> None:
    record = token_record()
    record["mentions"].append({"span": [70, 77], "text": "Wrapped", "type": "nil", "target": None})
    lines = builder.evidence(record, linked=False)
    assert '-- "Wrapped": a name in the question' in lines
    assert not any("Wrapped" in line and "IN <" in line for line in lines)
    assert f"-- \"nhận\": to_address = '{ALICE}' (from_address is the sender)" in lines


def test_a1_token_decimals_without_a_token_mention(builder: PromptBuilder) -> None:
    """ "Lượng token Zorblux mà Qwertyfoo nhận": both names NIL, so no token mention gives the
    decimals; the evidence names them instead of leaving {decimals}, which SqlRunner refuses."""
    record = token_record()
    record["mentions"] = [
        {"span": [0, 7], "text": "Zorblux", "type": "nil", "target": None},
        {"span": [11, 20], "text": "Qwertyfoo", "type": "nil", "target": None},
    ]  # fmt: skip
    text = "\n".join(builder.evidence(record, linked=False))
    assert "POWER(10, <decimals of the token>)" in text, text
    assert "{decimals}" not in text and "1e" not in text


def test_a1_several_nil_names_in_a_filter_leave_out_a_token(builder: PromptBuilder) -> None:
    record = token_record()
    record["mentions"] = [
        {"span": [0, 7], "text": "Zorblux", "type": "nil", "target": None},
        {"span": [11, 20], "text": "Qwertyfoo", "type": "nil", "target": None},
    ]  # fmt: skip
    record["properties"] = [
        {"sense_id": "received_by", "span": [54, 58], "text": "nhận", "implicit": False},
    ]  # fmt: skip
    line = next(x for x in builder.evidence(record, linked=False) if x.startswith('-- "nhận"'))
    assert line == (
        '-- "nhận": (to_address IN <addresses of "Zorblux"> OR to_address IN <addresses of '
        '"Qwertyfoo">) (from_address is the sender; keep the parentheses; leave out a name that '
        "is a token)"
    ), line
    one = token_record()
    one["mentions"] = [{"span": [0, 7], "text": "Zorblux", "type": "nil", "target": None}]
    one["properties"] = record["properties"]
    assert not any("leave out" in x for x in builder.evidence(one, linked=False))


def test_a1_a_typed_address_and_a_name_are_both_bound(builder: PromptBuilder) -> None:
    record = token_record()
    record["mentions"] = [
        {"span": [0, 7], "text": "Swapper", "type": "entity", "target": "swapper",
         "placeholder": "E1"},
        {"span": [11, 53], "text": ALICE, "type": "literal_address", "target": ALICE},
    ]  # fmt: skip
    record["properties"] = [
        {"sense_id": "received_by", "span": [54, 58], "text": "nhận", "implicit": False},
    ]  # fmt: skip
    assert builder.evidence(record, linked=False)[1] == (
        f'-- "nhận": (to_address IN <addresses of "Swapper"> OR to_address = \'{ALICE}\') '
        "(from_address is the sender; keep the parentheses)"
    )


def test_a1_still_abstains_on_what_the_data_cannot_hold(builder: PromptBuilder) -> None:
    record = builder.linker.link("Số dư của Swapper là bao nhiêu?")
    assert builder.build(record, PromptOptions(entities="none"))["decision"] == "unsupported"


def test_a2_gives_the_knowledge_base_tables(db: Path, builder: PromptBuilder) -> None:
    record = builder.linker.link("Swapper nhận bao nhiêu ETH?")
    with pytest.raises(ValueError, match="kb_schema"):
        builder.build(record, PromptOptions(entities="kb-tables"))
    kb = load_kb_schema(db, examples=False)
    a2 = PromptBuilder(builder.linker, builder.schema, kb)
    prompt = a2.build(record, PromptOptions(entities="kb-tables"))
    system, user = (m["content"] for m in prompt["messages"])
    assert "schema prefix (link.entity_aliases)" in system
    assert "link.entity_aliases.alias_norm" in system
    assert "canonical_id is the entity or an entity under it" in system
    assert "the one with the most callers (link.token_stats.callers)" in system
    assert "In a from_address or to_address filter a name names an entity or a wallet" in system
    assert "climbing parent by parent while the parent has the class too" in system
    assert "whose own row (entity_id = canonical_id) has kind 'group'" in system
    assert "'x' = ANY(classes)" in system
    assert "- Use only the tables of the schema, without" not in system
    assert "{E1}" not in system and "no list functions." not in system
    schema = user_part(prompt, "Schema")
    assert schema.count("CREATE TABLE") == 11
    assert [t for t in re.findall(r"CREATE TABLE (\S+)", schema) if t.startswith("link.")] == [
        "link.entity_aliases", "link.entities", "link.entity_addresses",
        "link.entity_classes", "link.token_stats",
    ]  # fmt: skip
    assert "  alias_norm VARCHAR,  -- The name in lower case" in schema
    assert user_part(prompt, "Evidence") == user_part(
        builder.build(record, PromptOptions(entities="none")), "Evidence"
    )


def test_a_baseline_rule_must_exist(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(prompt_module, "SYSTEM_PROMPT_TEMPLATE", "Data of {period}.\nRules:\n")
    with pytest.raises(ValueError, match="no rule"):
        prompt_module.system_prompt("September 2026", "none")
    assert prompt_module.system_prompt("September 2026") == "Data of September 2026.\nRules:\n"


def test_the_baselines_run_on_the_knowledge_base_tables(db: Path) -> None:
    with SqlRunner(db, timeout=5) as runner:
        run = runner.run(
            "SELECT count(*) FROM transactions WHERE to_address IN (SELECT a.address FROM "
            "link.entity_aliases s JOIN link.entity_addresses a ON a.canonical_id = s.target_id "
            "WHERE s.alias_norm = 'swapper' AND s.target_type = 'entity')",
            {},
        )
    assert run.ok, run.error


@pytest.mark.parametrize(
    "options",
    [
        {"entities": "some"},
        {"entities": "none", "placeholders": False},
        {"entities": "kb-tables", "evidence": False},
    ],
)
def test_entities_option_is_checked(options: dict) -> None:
    with pytest.raises(ValueError):
        PromptOptions(**options)


@pytest.mark.skipif(not REAL_MULTI_DB.is_file(), reason="needs the two-month database")
def test_kb_examples_name_nothing_the_benchmarks_ask_about() -> None:
    """The example rows of the A2 tables exist; no benchmark question says their names, names
    them as a target, or names an address they own."""
    kb = load_kb_schema(REAL_MULTI_DB)
    shown = {e for columns in kb.columns.values() for c in columns for e in c.examples}
    assert {"deribit", "uphold", "strk", "cex", "GALA"} <= shown
    with duckdb.connect(str(REAL_MULTI_DB), read_only=True) as con:
        owner = dict(con.execute(
            "SELECT address, canonical_id FROM link.entity_addresses").fetchall())  # fmt: skip
        names = {normalize_alias(n) for (n,) in con.execute(
            "SELECT alias FROM link.entity_aliases WHERE target_id IN ('deribit', 'uphold', "
            "'0xca14007eff0db1f8135f4c25b34de49ab0d42766', "
            "'0xd1d2eb1b1e90b638588728b4130137d262c87cae')").fetchall()}  # fmt: skip
    names |= {"centralized exchange", "mining pool", "san giao dich tap trung", "pool dao"}
    named, owners, text = set(), set(), []
    for path in BENCHMARKS:
        for line in path.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            text.append(f" {normalize_alias(record['question'])} ")
            for m in record["mentions"]:
                named.add(str(m.get("target")))
                owners.add(owner.get(str(m.get("target"))))
    assert not shown & named
    assert not {"deribit", "uphold"} & owners
    said = [n for n in names if any(f" {n} " in t for t in text)]
    assert not said


# The A2 conventions as SQL, written from the A2 rules alone: they must give the gold's addresses.
ENTITY_SQL = """
WITH RECURSIVE e AS (
  SELECT c.canonical_id AS id, p.canonical_id AS parent
  FROM link.entities c JOIN link.entities p ON p.entity_id = c.parent_id
  WHERE p.canonical_id <> c.canonical_id),
tree(id) AS (SELECT $id UNION SELECT e.id FROM e JOIN tree ON e.parent = tree.id)
SELECT DISTINCT address FROM link.entity_addresses
WHERE canonical_id IN (SELECT id FROM tree) ORDER BY 1"""
ENTITY_NAME_SQL = """
SELECT target_id FROM link.entity_aliases WHERE alias_norm = $name AND target_type = 'entity'"""
WALLET_SQL = """
SELECT target_id FROM link.entity_aliases WHERE alias_norm = $name AND target_type = 'address'"""
TOKEN_SQL = """
SELECT a.target_id FROM link.entity_aliases a JOIN link.token_stats s ON s.address = a.target_id
WHERE a.alias_norm = $name AND a.target_type = 'token'
ORDER BY s.callers DESC LIMIT 1"""
CLASS_SQL = """
WITH RECURSIVE e AS (
  SELECT c.canonical_id AS id, p.canonical_id AS parent
  FROM link.entities c JOIN link.entities p ON p.entity_id = c.parent_id
  WHERE p.canonical_id <> c.canonical_id),
info AS (
  SELECT canonical_id AS id, arg_min(kind, entity_id <> canonical_id) AS kind,
         bool_or($class = ANY(classes)) AS has
  FROM link.entities GROUP BY 1),
climb(id, cur, depth) AS (
  SELECT id, id, 0 FROM info WHERE has AND kind <> 'group'
  UNION ALL
  SELECT climb.id, e.parent, depth + 1 FROM climb JOIN e ON e.id = climb.cur
  JOIN info p ON p.id = e.parent WHERE p.has),
top AS (SELECT id, arg_max(cur, depth) AS member FROM climb GROUP BY 1),
addr AS (
  SELECT top.member, a.address FROM top JOIN link.entity_addresses a ON a.canonical_id = top.id
  UNION
  SELECT a.canonical_id, a.address FROM link.entity_addresses a
  JOIN info ON info.id = a.canonical_id WHERE info.kind = 'group' AND $class = ANY(a.classes)),
members AS (SELECT * FROM addr WHERE address NOT IN (SELECT address FROM link.token_stats)),
calls AS (
  SELECT m.member, count(t.to_address) AS n FROM members m LEFT JOIN transactions t
    ON t.to_address = m.address AND t.block_timestamp >= $start AND t.block_timestamp < $end
  GROUP BY 1),
ranked AS (SELECT member FROM calls ORDER BY n DESC, member LIMIT $n)
SELECT DISTINCT address FROM members WHERE member IN (SELECT member FROM ranked) ORDER BY 1"""


@pytest.mark.skipif(
    not (REAL_MULTI_DB.is_file() and DEV_MULTI.is_file()), reason="needs the two-month data"
)
def test_the_a2_conventions_give_the_gold_addresses() -> None:
    """SQL that follows the A2 rules gives the gold targets of every entity (from its name to
    addresses_of), class (class_members, from the class id: the question writes "top 3 bridges",
    which the model has to read as the class), token and named wallet (from the name) of the
    two-month dev gold: the rules say all a right lookup needs."""
    linker = EntityLinker(load_resources(REAL_MULTI_DB, REAL_KNOWLEDGE_BASE))
    data = linker.resources.data_window
    checked = 0
    with SqlRunner(REAL_MULTI_DB, timeout=120) as runner:
        for line in DEV_MULTI.read_text(encoding="utf-8").splitlines():
            gold = json.loads(line)
            for m in gold["mentions"]:
                if m["type"] == "entity":  # an address filter: the entity row of the name
                    name = {"name": normalize_alias(m["text"])}
                    assert [i for (i,) in runner.con.execute(ENTITY_NAME_SQL, name).fetchall()] == [
                        m["target"]
                    ], (gold["question_id"], m["text"])
                    sql, want = ENTITY_SQL, linker.resources.addresses_of(m["target"])
                    params = {"id": m["target"]}
                elif m["type"] == "class":
                    window = linker.rank_window(gold)
                    members = linker.class_members(m["target"], m["top_n"], window)
                    want = sorted({a for _, addresses in members for a in addresses})
                    start, end = window or (data.start, data.end)
                    sql = CLASS_SQL
                    params = {"class": m["target"], "n": m["top_n"], "start": str(start),
                              "end": str(end)}  # fmt: skip
                elif m["type"] == "token":
                    sql, want = TOKEN_SQL, [m["target"]]
                    params = {"name": normalize_alias(m["text"])}
                elif m["type"] == "address":
                    sql, want = WALLET_SQL, [m["target"]]
                    params = {"name": normalize_alias(m["text"])}
                else:
                    continue
                got = [a for (a,) in runner.con.execute(sql, params).fetchall()]
                assert got == want, (gold["question_id"], m["target"])
                checked += 1
    assert checked >= 170  # dev: 78 entities and classes, 60 tokens, 41 wallets


@pytest.mark.skipif(
    not (REAL_MULTI_DB.is_file() and DEV_MULTI.is_file()), reason="needs the two-month data"
)
def test_default_prompts_are_unchanged() -> None:
    """The default prompts of the two-month dev set are still those of the stored run."""
    stored = Path(__file__).parent.parent / "data/prompts-multi/dev.predictions.prompts.jsonl"
    linking = Path(__file__).parent.parent / "data/linking-multi/dev.predictions.jsonl"
    linker = EntityLinker(load_resources(REAL_MULTI_DB, REAL_KNOWLEDGE_BASE), class_rank="question")
    builder = PromptBuilder(linker, load_schema(REAL_MULTI_DB))
    built = [builder.build(json.loads(x)) for x in linking.read_text().splitlines()]
    assert built == [json.loads(x) for x in stored.read_text().splitlines()]


@pytest.mark.skipif(
    not (REAL_MULTI_DB.is_file() and DEV_MULTI.is_file()), reason="needs the two-month data"
)
@pytest.mark.parametrize("entities, tag", [("none", "no-entities"), ("kb-tables", "kb-tables")])
def test_baseline_prompts_are_unchanged(entities: str, tag: str) -> None:
    """The A1 and A2 prompts of the two-month dev set are still those of the locked run."""
    stored = (
        Path(__file__).parent.parent / f"data/prompts-multi/dev.predictions.prompts.{tag}.jsonl"
    )
    linking = Path(__file__).parent.parent / "data/linking-multi/dev.predictions.jsonl"
    linker = EntityLinker(load_resources(REAL_MULTI_DB, REAL_KNOWLEDGE_BASE), class_rank="question")
    builder = PromptBuilder(linker, load_schema(REAL_MULTI_DB), load_kb_schema(REAL_MULTI_DB))
    options = PromptOptions(entities=entities)
    built = [builder.build(json.loads(x), options) for x in linking.read_text().splitlines()]
    assert built == [json.loads(x) for x in stored.read_text().splitlines()]
