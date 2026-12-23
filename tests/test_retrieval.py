"""Baseline A3: candidates of the knowledge base by string match alone (`sql.retrieval`)."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import FAKE, TOKEN

from eth_nl2sql import cli
from eth_nl2sql.cli import _prompt_options, main
from eth_nl2sql.linking.linker import EntityLinker
from eth_nl2sql.linking.resources import Target, load_resources
from eth_nl2sql.sql import retrieval
from eth_nl2sql.sql.prompt import (
    CANDIDATES_RULE,
    NO_CANDIDATES,
    PromptBuilder,
    PromptOptions,
    load_kb_schema,
    load_schema,
)
from eth_nl2sql.sql.retrieval import Retriever


def resources(
    aliases: dict[str, list[tuple[str, str]]], tokens: dict[str, list[str]] | None = None
):
    """The two fields of LinkingResources that the retriever reads."""
    return SimpleNamespace(
        aliases={n: {Target(k, i) for k, i in ts} for n, ts in aliases.items()},
        tokens_by_norm=tokens or {},
    )


def names(retriever: Retriever, question: str) -> list[tuple[str, float]]:
    return [(c.name, c.score) for c in retriever.candidates(question)]


def test_an_exact_name_and_close_names_are_candidates() -> None:
    r = Retriever(resources({"swapper": [("entity", "swapper")], "swapped": [("entity", "b")]}))
    found = r.candidates("How much ETH did Swapper receive?")
    assert [(c.text, c.name, c.score) for c in found] == [
        ("Swapper", "swapper", 100.0),
        ("Swapper", "swapped", pytest.approx(85.71, abs=0.01)),
    ]
    assert names(r, "How much ETH did Swaper receive?")[0] == (
        "swapper",
        pytest.approx(92.31, abs=0.01),
    )


def test_close_names_count_beside_an_exact_one() -> None:
    """The plural "swappers" is a token too: the entity "swapper" must still be found."""
    r = Retriever(resources({"swapper": [("entity", "swapper")]}, {"swappers": ["0xb"]}))
    assert names(r, "the swappers") == [
        ("swappers", 100.0),
        ("swapper", pytest.approx(93.33, abs=0.01)),
    ]


def test_short_words_are_matched_exactly_only() -> None:
    r = Retriever(resources({"op": [("token", "0x1")], "ox": [("token", "0x2")]}))
    assert names(r, "OP or OX?") == [("op", 100.0), ("ox", 100.0)]
    assert names(r, "OQ?") == []


def test_function_words_and_numbers_are_not_looked_up() -> None:
    r = Retriever(resources({"the": [("entity", "the")], "2026": [("token", "0x1")],
                             "swapper": [("entity", "swapper")]}))  # fmt: skip
    assert names(r, "the volume of Swapper in 2026") == [("swapper", 100.0)]
    assert "the" in retrieval.FUNCTION_WORDS and "cua" in retrieval.FUNCTION_WORDS
    assert not {"safe", "curve", "maker", "sky", "blur"} & retrieval.FUNCTION_WORDS  # entity names


def test_ranking_and_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    r = Retriever(resources({
        "usd coin": [("token", "0x1")],
        "coin": [("token", "0x2"), ("token", "0x3")],
        "usd": [("token", "0x4")],
        "usd coins": [("token", "0x5")],
    }))  # fmt: skip
    # exact first, then the longer span, then fewer targets; fuzzy after every exact match
    assert names(r, "USD Coin") == [
        ("usd coin", 100.0), ("usd", 100.0), ("coin", 100.0),
        ("usd coins", pytest.approx(94.12, abs=0.01)),
    ]  # fmt: skip
    monkeypatch.setattr(retrieval, "MAX_NAMES", 2)
    assert [n for n, _ in names(r, "USD Coin")] == ["usd coin", "usd"]


def test_a_name_is_kept_once_at_its_best_match() -> None:
    r = Retriever(resources({"swapper": [("entity", "swapper")]}))
    [c] = r.candidates("Swaper or Swapper?")
    assert (c.text, c.score) == ("Swapper", 100.0)


def test_the_line_shows_few_targets_in_id_order(monkeypatch: pytest.MonkeyPatch) -> None:
    """No prior: the targets shown are the first by id, whatever their activity."""
    tokens = [f"0x{i:02d}" for i in range(9, 0, -1)]
    r = Retriever(resources({"usd coin": [("entity", "circle")]}, {"usd coin": tokens}))
    [c] = r.candidates("USD Coin")
    assert c.line() == (
        '-- "USD Coin" ~ "usd coin" (exact): entity circle; token 0x01, 0x02; '
        "and 7 more with this name"
    )
    monkeypatch.setattr(retrieval, "MAX_TARGETS", 10)
    assert c.line().endswith("token 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09")
    r = Retriever(resources({"swapper": [("entity", "swapper")]}))
    assert r.block("Swaper") == ['-- "Swaper" ~ "swapper" (similarity 92): entity swapper']
    assert r.block("nothing here") == []


def test_a_name_with_a_function_word_at_an_edge_is_matched_exactly_only() -> None:
    r = Retriever(resources({
        "the mixer": [("entity", "tornado-cash")], "mixer": [("class", "mixer")],
        "cho nft": [("class", "nft-marketplace")], "the mixers": [("entity", "x")],
        "in": [("token", "0x1")],
    }))  # fmt: skip
    found = names(r, "How much did the mixer receive?")
    assert found[:2] == [("the mixer", 100.0), ("mixer", 100.0)]
    assert "the mixers" not in dict(found)  # "the mixer" is looked up exactly, not fuzzily
    assert names(r, "Chợ NFT nào?") == [("cho nft", 100.0)]
    assert names(r, "in or on") == []  # a function word alone is not looked up


def test_a_plural_names_its_class() -> None:
    r = Retriever(resources({"bridge": [("class", "bridge")], "l2": [("class", "layer-2")],
                             "l2s": [("token", "0x1")]}))  # fmt: skip
    assert names(r, "top 4 bridges") == [("bridge", 100.0)]
    assert names(r, "top 3 L2s") == [("l2", 100.0), ("l2s", 100.0)]  # both exact: by name


def test_the_longest_name_is_of_max_ngram_words() -> None:
    five, six = "a1 b2 c3 d4 e5", "a1 b2 c3 d4 e5 f6"
    r = Retriever(resources({five: [("token", "0x5")], six: [("token", "0x6")]}))
    found = dict(names(r, six.upper()))
    assert found[five] == 100.0 and found[six] < 100.0  # six words: only fuzzily, from five


def test_per_span_keeps_the_closest_names() -> None:
    r = Retriever(resources({f"swapper{i}": [("entity", f"s{i}")] for i in range(1, 8)}))
    assert len(r.candidates("Swapper")) == retrieval.PER_SPAN


def test_the_text_is_the_question_s() -> None:
    r = Retriever(resources({"tornado cash": [("entity", "tornado-cash")]}))
    assert [c.text for c in r.candidates("Tornado.Cash")] == ["Tornado.Cash"]
    assert r.block("ví Tornado\nCash") == [
        '-- "Tornado Cash" ~ "tornado cash" (exact): entity tornado-cash'
    ]
    assert r.candidates("") == [] and r.candidates("  ?! ") == []


def test_settings_name_every_constant() -> None:
    r = Retriever(resources({"swapper": [("entity", "swapper")]}))
    settings = retrieval.settings(r)
    assert {k: settings[k] for k in ("max_ngram", "cutoff", "per_span", "max_names", "max_targets",
                                     "fuzzy_min_chars", "scorer", "names")} == {
        "max_ngram": 5, "cutoff": 80, "per_span": 5, "max_names": 10, "max_targets": 3,
        "fuzzy_min_chars": 3, "scorer": "rapidfuzz.fuzz.ratio", "names": 1,
    }  # fmt: skip
    assert settings["rapidfuzz"] and len(settings["function_words_sha256"]) == 64
    other = Retriever(resources({"swapper": [("entity", "other")]}))
    assert retrieval.settings(other)["index_sha256"] != settings["index_sha256"]
    assert "index_sha256" not in retrieval.settings()


# ---- the A3 prompt -------------------------------------------------------------------------------


@pytest.fixture
def a3(db: Path, knowledge_base_dir: Path) -> PromptBuilder:
    linker = EntityLinker(load_resources(db, knowledge_base_dir))
    return PromptBuilder(
        linker, load_schema(db), load_kb_schema(db, examples=False), Retriever(linker.resources)
    )


def user_part(prompt: dict, title: str) -> str:
    user = prompt["messages"][1]["content"]
    return user.split(f"### {title}\n", 1)[1].split("\n\n###", 1)[0]


def test_a3_is_a2_with_the_candidates(a3: PromptBuilder) -> None:
    record = a3.linker.link("Swaper nhận bao nhiêu USDT?")
    prompt = a3.build(record, PromptOptions(entities="retrieved"))
    a2 = a3.build(record, PromptOptions(entities="kb-tables"))
    system, user = (m["content"] for m in prompt["messages"])
    a2_system, a2_user = (m["content"] for m in a2["messages"])
    assert system.replace("\n" + CANDIDATES_RULE, "", 1) == a2_system
    assert system.count(CANDIDATES_RULE) == 1 and CANDIDATES_RULE not in a2_system
    evidence = "### Evidence\n" + user_part(a2, "Evidence") + "\n\n"
    candidates = "### Candidates\n" + user_part(prompt, "Candidates") + "\n\n"
    assert user == a2_user.replace(evidence, evidence + candidates, 1)
    assert user_part(prompt, "Schema") == user_part(a2, "Schema")  # the link.* tables too
    assert user_part(prompt, "Candidates").splitlines() == [
        '-- "USDT" ~ "usdt" (exact): token ' + ", ".join(sorted([TOKEN, FAKE])),
        '-- "Swaper" ~ "swapper" (similarity 92): entity swapper',
    ]
    assert prompt["decision"] == "sql" and "{E1}" not in system


def test_a3_without_candidates_says_so(a3: PromptBuilder) -> None:
    record = a3.linker.link("Mỗi ngày từ 1/9 đến 2/9 có bao nhiêu block?")
    prompt = a3.build(record, PromptOptions(entities="retrieved"))
    assert user_part(prompt, "Candidates") == NO_CANDIDATES


def test_a3_needs_the_retriever_and_the_tables(a3: PromptBuilder) -> None:
    record = a3.linker.link("Swapper nhận bao nhiêu ETH?")
    no_retriever = PromptBuilder(a3.linker, a3.schema, a3.kb_schema)
    with pytest.raises(ValueError, match="retriever"):
        no_retriever.build(record, PromptOptions(entities="retrieved"))
    with pytest.raises(ValueError, match="kb_schema"):
        PromptBuilder(a3.linker, a3.schema, None, a3.retriever).build(
            record, PromptOptions(entities="retrieved")
        )
    with pytest.raises(ValueError):
        PromptOptions(entities="retrieved", placeholders=False)


def test_build_prompts_retrieved(
    db: Path,
    knowledge_base_dir: Path,
    property_senses_dir: Path,
    tmp_path: Path,
    a3: PromptBuilder,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli, "load_kb_schema", lambda db: load_kb_schema(db, examples=False))
    linking = tmp_path / "dev.predictions.jsonl"
    linking.write_text(json.dumps(a3.linker.link("Swaper nhận bao nhiêu ETH?", "q1")) + "\n")
    out = tmp_path / "out.jsonl"
    argv = ["build-prompts", "--db", str(db), "--input", str(linking), "--entities", "retrieved",
            "--knowledge-base-dir", str(knowledge_base_dir),
            "--property-senses-dir", str(property_senses_dir), "--output", str(out)]  # fmt: skip
    assert main(argv) == 0
    [prompt] = [json.loads(x) for x in out.read_text().splitlines()]
    assert "### Candidates\n" in prompt["messages"][1]["content"]
    meta = json.loads(out.with_name(out.name + ".meta.json").read_text())
    assert meta["options"]["entities"] == "retrieved"
    assert meta["retrieval"] == retrieval.settings(Retriever(a3.linker.resources))


def test_the_a3_file_tag() -> None:
    args = SimpleNamespace(no_evidence=False, literal=False, schema="full", entities="retrieved")
    assert _prompt_options(args) == (PromptOptions(entities="retrieved"), "prompts.retrieved")
