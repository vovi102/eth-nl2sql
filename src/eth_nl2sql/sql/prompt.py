"""B6 and B7: the prompt of the SQL model, built from a linking record (proposed-method.md §4-5).

The input is a record in the format of linking-labels.md, from the linker or from the gold
(oracle linking), so every ablation of proposed-method.md §7 runs from the same function:

- `evidence=False`: schema and question only (no linking).
- `placeholders=False`: the evidence names the addresses literally instead of {E1}.
- `schema="linked"`: only the tables the linked property senses touch (B6), else all six.
- `entities="none"` (baseline A1) and `entities="kb-tables"` (baseline A2): the linker's spans,
  types and property senses are kept, its resolution to knowledge-base targets is not. The
  evidence keeps the senses and the time, but writes a named thing as <addresses of "...">
  instead of {E1} and its description, and a NIL name as a name like the others; A2 also gives
  the knowledge-base tables (`load_kb_schema`) and their conventions, for the model to look the
  names up itself.
- `entities="retrieved"` (baseline A3): A2 and a Candidates block of knowledge-base names that
  look like words of the question, by string match alone (`sql.retrieval`, CodeS-style): no
  activity prior, no type hint, no NIL.

A record with an unsupported sense, or (when entities are linked) a NIL mention, gets no prompt:
the pipeline answers that the data cannot tell, or that it does not know the name
(linking-labels.md §5, example 7).
Nor does a record whose time range holds no day of the data, or one where nothing at all was
recognized (no name, property or time): the data cannot answer either (`abstain`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import duckdb

from eth_nl2sql.ingest.bigquery import MONTH_NAMES
from eth_nl2sql.ingest.bigquery_schema import SOURCE_TABLES
from eth_nl2sql.linking.linker import (
    PLACEHOLDER_RE,
    EntityLinker,
    merged_placeholders,
    substitute_placeholders,
)
from eth_nl2sql.linking.time_expr import fold
from eth_nl2sql.sql.retrieval import Retriever

SCHEMA_MODES = ("full", "linked")
ENTITY_MODES = ("linked", "none", "kb-tables", "retrieved")
ADDRESS_MENTIONS = ("entity", "address", "class", "literal_address")
NO_TOKEN_DECIMALS = "<decimals of the token>"  # baselines: a token sense without a token mention
NIL_NAME = "nil_name"  # a NIL mention as the baselines see it (`_names_unlinked`)
TIME_COLUMN = {"blocks": "timestamp"}  # every other table: block_timestamp
# "block", "khối" (not "khối lượng", volume) in a question whose evidence names no table
BLOCK_WORD = re.compile(r"(?<!\w)(?:blocks?|khoi(?!\s+luong))(?!\w)")
# A ranking in a folded question: "nhiều giao dịch nhất", "lớn nhất", "top 10", "the most".
# Not "ít nhất" or "at least": mostly a lower bound ("ít nhất 5 giao dịch").
RANKING = re.compile(
    r"(?<!\w)(?:(?:nhieu|lon|cao|nho|thap)(?:\s+\S+){0,3}\s+nhat|top|most|fewest|largest"
    r"|highest|lowest|smallest|biggest)(?!\w)"
)
# A filter sense with one address column, for a question that names no address.
ONE_COLUMN_FILTER = re.compile(r"(\w+) IN \{E\}")


def abstain(record: dict, period: str = "", *, use_mentions: bool = True) -> tuple[str, str] | None:
    """(decision, answer) of a linking record the data cannot answer, else None: an unsupported
    sense, then a NIL name, then a time range outside the data, then nothing recognized.
    Without `use_mentions` (the baselines, which link no entity) a NIL name is no reason."""
    if record["unsupported"]:
        senses = ", ".join(u["sense_id"] for u in record["unsupported"])
        return "unsupported", f"The data cannot answer this ({senses})."
    nil = [m["text"] for m in record["mentions"] if m["type"] == "nil"]
    if nil and use_mentions:
        return "nil", f"Unknown name: {', '.join(nil)}."
    if "time_outside_data:all" in record["warnings"]:
        held = f"The data holds {period} only; " if period else ""
        return "unsupported", f"{held}this time range has no rows."
    if not record["mentions"] and not record["properties"] and not record["time"]:
        return "unsupported", "Nothing in the question was recognized: no name, property or time."
    return None


SYSTEM_PROMPT_TEMPLATE = """\
You write one DuckDB SQL query that answers a question about Ethereum mainnet data of \
{period}.
Rules:
- Use only the tables of the schema, without a schema prefix.
- Timestamps are UTC.
- Never filter tokens or entities by symbol or name; use the addresses the evidence gives.
- Use standard SQL: no QUALIFY, no EXCLUDE, no list functions.
- Reply with the query in a ```sql code block and nothing else."""


TABLES_RULE = "- Use only the tables of the schema, without a schema prefix."
NAMES_RULE = (
    "- Never filter tokens or entities by symbol or name; use the addresses the evidence gives."
)
SQL_RULE = "- Use standard SQL: no QUALIFY, no EXCLUDE, no list functions."
NAMES_AS_TEXT = (
    '- The evidence writes a named token, entity, wallet or class as <addresses of "...">, and '
    'the decimals of a token as <decimals of "...">: find them'
)
# The baselines (`entities` of PromptOptions) replace the rules above, rule for rule. A2 also
# states the conventions of the knowledge base that the gold follows (addresses_of and
# class_members of the linker), so a right lookup can give the gold's addresses.
BASELINE_RULES = {
    "none": {NAMES_RULE: NAMES_AS_TEXT + " with the tables of the schema."},
    "kb-tables": {
        TABLES_RULE: "- Use only the tables of the schema. Write the knowledge-base tables with "
        "their schema prefix (link.entity_aliases), the other tables without one.",
        NAMES_RULE: NAMES_AS_TEXT + " in the knowledge-base tables. Match the name against "
        "link.entity_aliases.alias_norm (lower case, without accents, đ as d, punctuation as "
        "spaces); target_type and target_id say what it names. A name that several tokens share "
        "names the one with the most callers (link.token_stats.callers). In a from_address "
        "or to_address filter a name names an entity or a wallet; in a token_address filter, "
        "a token.\n"
        "- The addresses of an entity (a canonical_id): the link.entity_addresses rows whose "
        "canonical_id is the entity or an entity under it, recursively (link.entities.parent_id "
        "is the entity_id of the parent; go on from that row's canonical_id).\n"
        "- The members of a class: an entity whose link.entities rows have the class counts, "
        "with the addresses of its rows, as the entity reached by climbing parent by parent "
        "while the parent has the class too; an entity whose own row (entity_id = canonical_id) "
        "has kind 'group' does not climb and counts alone, with only its addresses whose "
        "link.entity_addresses.classes have the class. Token contracts (link.token_stats.address) "
        "are no member addresses. Rank the members by calls (transactions whose to_address is "
        "one of their addresses) in the days the evidence says, ties by canonical_id.",
        SQL_RULE: "- Use standard SQL: no QUALIFY, no EXCLUDE, no list functions other than "
        "'x' = ANY(classes) on the list columns of the knowledge-base tables.",
    },
}
# A3: the rules of A2, and the candidates of string-match retrieval (`sql.retrieval`).
CANDIDATES_RULE = (
    "- The candidates list names of the knowledge base that look like words of the question, "
    "found by string match alone: a candidate may be wrong and a name may be missing; check "
    "them in the knowledge-base tables."
)
BASELINE_RULES["retrieved"] = BASELINE_RULES["kb-tables"] | {
    NAMES_RULE: BASELINE_RULES["kb-tables"][NAMES_RULE] + "\n" + CANDIDATES_RULE
}
NO_CANDIDATES = "-- No name of the knowledge base looks like a word of the question."
KB_MODES = ("kb-tables", "retrieved")  # the modes that give the knowledge-base tables


def system_prompt(period: str, entities: str = "linked") -> str:
    """The system message for data of `period` (Window.label, e.g. "September 2026")."""
    text = SYSTEM_PROMPT_TEMPLATE.format(period=period)
    for rule, baseline in BASELINE_RULES.get(entities, {}).items():
        if rule not in text:
            raise ValueError(f"the system prompt has no rule {rule!r} to replace")
        text = text.replace(rule, baseline)
    return text


PLACEHOLDER_RULE = (
    "- Write a placeholder such as {E1} exactly as the evidence gives it, where a list of "
    "addresses goes (to_address IN {E1}); it is replaced by the addresses after generation."
)

# What an implicit sense adds, since the question does not say it (linking-labels.md §3).
IMPLICIT_TEXT = {
    "tx_success": "only successful transactions",
    "of_token": "only transfers of that token",
}
# property_senses.unit is written in Vietnamese; the evidence is English. Units are shown for
# measures only: a count says its unit itself.
UNITS_EN = {"đơn vị token": "token units", "giao dịch": "transactions"}


@dataclass(frozen=True)
class Column:
    name: str
    data_type: str
    description: str
    examples: tuple[str, ...]


@dataclass(frozen=True)
class Schema:
    tables: dict[str, str]  # table -> description, in the order of SOURCE_TABLES
    columns: dict[str, tuple[Column, ...]]  # table -> columns in table order

    def ddl(self, tables: list[str]) -> str:
        """CREATE TABLE statements with BigQuery's description and 2 examples per column."""
        blocks = []
        for table in tables:
            lines = [f"-- {self.tables[table]}", f"CREATE TABLE {table} ("]
            columns = self.columns[table]
            for k, c in enumerate(columns):
                comma = "," if k < len(columns) - 1 else ""
                note = c.description.rstrip(".") + "."
                if c.examples:  # a list column's examples are list literals already
                    shown = c.examples if c.data_type.endswith("[]") else map(repr, c.examples)
                    note += " Examples: " + ", ".join(shown)
                lines.append(f"  {c.name} {c.data_type}{comma}  -- {note}")
            lines.append(");")
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks)


# Baseline A2: the knowledge-base tables the model may query, with the columns it needs, a
# hand-written description each, and example rows (by a WHERE on the table) of names that no
# question of the benchmarks says, nor owns an address one names (Deribit, Uphold, StarkNet
# Token, Gala, cex; test_kb_examples_name_nothing_the_benchmarks_ask_about).
KB_TABLES: tuple[tuple[str, str, str, tuple[tuple[str, str], ...]], ...] = (
    (
        "link.entity_aliases",
        "Names of the entities, wallets, classes and tokens of the knowledge base; one row per "
        "name and target.",
        "(alias = 'Deribit' AND target_type = 'entity') OR (alias = 'STRK' AND target_id "
        "= '0xca14007eff0db1f8135f4c25b34de49ab0d42766')",
        (
            ("alias", "The name as written"),
            (
                "alias_norm",
                "The name in lower case, without accents, đ as d, punctuation as "
                "spaces; match names here",
            ),
            (
                "target_type",
                "What the name names: entity, address (a wallet or contract), class or token",
            ),
            (
                "target_id",
                "entity: link.entities.canonical_id; address: the address itself; "
                "class: link.entity_classes.class_id; token: the token contract address",
            ),
        ),
    ),
    (
        "link.entities",
        "Entities of the knowledge base: protocols, exchanges, groups of wallets. Rows with one "
        "canonical_id are one entity.",
        "entity_id IN ('uphold', 'uphold-com')",
        (
            ("entity_id", "Id of the row"),
            ("canonical_id", "Id of the entity the row is part of"),
            ("name", "Name of the entity"),
            ("parent_id", "entity_id of the entity it belongs to, NULL for none"),
            (
                "kind",
                "What the entity is: protocol, exchange, group (of wallets), issuer and so on",
            ),
            ("classes", "class_id of the classes of the entity"),
            ("address_set", "closed: all its addresses are listed; open: only the known ones"),
        ),
    ),
    (
        "link.entity_addresses",
        "Known addresses (wallets and contracts) of each entity.",
        "address IN ('0x1c727a55ea3c11b0ab7d3a361fe0f3c47ce6de5d', "
        "'0x340d693ed55d7ba167d184ea76ea2fd092a35bdc')",
        (
            ("entity_id", "The row of link.entities"),
            ("canonical_id", "The entity (link.entities.canonical_id)"),
            ("address", "The address"),
            ("name_tag", "Name of this address"),
            ("classes", "class_id of the classes of this address itself"),
            ("is_contract", "Whether the address is a contract, NULL if unknown"),
        ),
    ),
    (
        "link.entity_classes",
        "Classes of entities (exchange, bridge, ...).",
        "class_id IN ('cex', 'mining-pool')",
        (
            ("class_id", "Id of the class"),
            ("name_en", "English name of the class"),
            ("name_vi", "Vietnamese name of the class"),
        ),
    ),
    (
        "link.token_stats",
        "Every token of the tokens table, with its activity in the data.",
        "address IN ('0xca14007eff0db1f8135f4c25b34de49ab0d42766', "
        "'0xd1d2eb1b1e90b638588728b4130137d262c87cae')",
        (
            ("address", "The token contract address"),
            ("symbol", "Symbol of the token"),
            ("name", "Name of the token"),
            ("decimals", "Decimals of the token"),
            ("callers", "Distinct addresses that called the token contract in the data"),
            ("calls", "Transactions to the token contract in the data"),
            ("transfers", "Transfers of the token in the data"),
        ),
    ),
)


def load_kb_schema(db_path: Path, *, examples: bool = True) -> Schema:
    """KB_TABLES of the database (its link schema, built by build-db), for baseline A2. The two
    example rows of each table must exist; `examples=False` (a test database) shows none."""
    tables, columns = {}, {}
    with duckdb.connect(str(db_path), read_only=True) as con:
        for table, description, where, wanted in KB_TABLES:
            schema_name, table_name = table.split(".")
            types = dict(
                con.execute(
                    "SELECT column_name, data_type FROM information_schema.columns "
                    "WHERE table_schema = ? AND table_name = ?",
                    [schema_name, table_name],
                ).fetchall()
            )
            names = [name for name, _ in wanted]
            rows = []
            if examples:
                rows = con.execute(
                    f"SELECT {', '.join(names)} FROM {table} WHERE {where} ORDER BY ALL"
                ).fetchall()
            if examples and len(rows) != 2:
                raise ValueError(f"{table}: {len(rows)} example rows instead of 2 ({where})")
            tables[table] = description
            columns[table] = tuple(
                Column(name, types[name], note,
                       tuple(_example(row[k]) for row in rows if row[k] is not None))
                for k, (name, note) in enumerate(wanted)
            )  # fmt: skip
    return Schema(tables, columns)


def _example(value: object) -> str:
    """An example value as Schema.ddl shows it; a list as a DuckDB list literal."""
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, list):
        return "[" + ", ".join(f"'{v}'" for v in value) + "]"
    return str(value)


def load_schema(db_path: Path) -> Schema:
    """meta.tables and meta.columns of the database (built by build-db)."""
    with duckdb.connect(str(db_path), read_only=True) as con:
        tables = dict(con.execute("SELECT table_name, description FROM meta.tables").fetchall())
        rows = con.execute(
            "SELECT table_name, column_name, data_type, description, examples "
            "FROM meta.columns ORDER BY table_name, ordinal"
        ).fetchall()
    columns: dict[str, list[Column]] = {t: [] for t in tables}
    for table, name, data_type, description, examples in rows:
        columns[table].append(Column(name, data_type, description, tuple(examples)))
    order = [t for t in SOURCE_TABLES if t in tables]
    return Schema({t: tables[t] for t in order}, {t: tuple(columns[t]) for t in order})


@dataclass(frozen=True)
class PromptOptions:
    evidence: bool = True
    placeholders: bool = True
    schema: str = "full"
    entities: str = "linked"

    def __post_init__(self) -> None:
        if self.schema not in SCHEMA_MODES:
            raise ValueError(f"schema must be one of {SCHEMA_MODES}, not {self.schema!r}")
        if self.entities not in ENTITY_MODES:
            raise ValueError(f"entities must be one of {ENTITY_MODES}, not {self.entities!r}")
        if self.entities != "linked" and not (self.evidence and self.placeholders):
            raise ValueError(f"entities={self.entities!r} needs the evidence with placeholders")


class PromptBuilder:
    def __init__(
        self,
        linker: EntityLinker,
        schema: Schema,
        kb_schema: Schema | None = None,
        retriever: Retriever | None = None,
    ) -> None:
        self.linker = linker
        self.schema = schema
        self.kb_schema = kb_schema  # baselines A2 and A3 (entities="kb-tables", "retrieved")
        self.retriever = retriever  # baseline A3
        res = linker.resources
        self.period = res.data_window.label  # "September 2026", "September–October 2026"
        self.address_names = {
            a["address"]: (a["name_tag"], eid, a["is_contract"])
            for eid, rows in res.entity_addresses.items()
            for a in rows
        }

    def build(self, record: dict, options: PromptOptions | None = None) -> dict:
        """{question_id, decision, messages | answer, tables, chars} for one linking record."""
        options = options or PromptOptions()
        linked = options.entities == "linked"
        out = {"question_id": record.get("question_id"), "question": record["question"]}
        if options.evidence:
            abstained = abstain(record, self.period, use_mentions=linked)
            if abstained:
                return out | {"decision": abstained[0], "answer": abstained[1]}

        tables = self._tables(record, options)
        system = system_prompt(self.period, options.entities)
        if options.evidence and options.placeholders and linked:
            system += "\n" + PLACEHOLDER_RULE
        schema = self.schema.ddl(tables)
        if options.entities in KB_MODES:
            if self.kb_schema is None:
                raise ValueError(
                    f"entities={options.entities!r} needs the PromptBuilder's kb_schema"
                )
            schema += "\n\n" + self.kb_schema.ddl(list(self.kb_schema.tables))
        if options.entities == "retrieved" and self.retriever is None:
            raise ValueError('entities="retrieved" needs the PromptBuilder\'s retriever')
        parts = [f"### Schema\n{schema}"]
        if options.evidence:
            evidence = "\n".join(self.evidence(record, linked=linked))
            if not options.placeholders:
                addresses = self.linker.placeholder_addresses(record)
                evidence = substitute_placeholders(evidence, addresses)
            parts.append(f"### Evidence\n{evidence}")
        if options.entities == "retrieved":
            lines = self.retriever.block(record["question"]) or [NO_CANDIDATES]
            parts.append("### Candidates\n" + "\n".join(lines))
        parts.append(f"### Question\n{record['question']}")
        user = "\n\n".join(parts)
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        return out | {
            "decision": "sql",
            "messages": messages,
            "tables": tables,
            "chars": len(system) + len(user),
        }

    # ---- B6: tables ------------------------------------------------------------------

    def _sense_tables(self, record: dict, *, skip_any: bool = False) -> list[set[str]]:
        senses = self.linker.resources.senses
        return [
            set(senses[p["sense_id"]]["table_name"])
            for p in record["properties"]
            if senses.get(p["sense_id"], {}).get("table_name")
            and not (skip_any and senses[p["sense_id"]]["applies_to"] == "any")
        ]

    def main_table(self, record: dict) -> str | None:
        """The one table every linked sense can use: token_transfers for "users of USDT".
        A sense of any table ("mỗi ngày") follows the others: blocks for "block mỗi ngày"."""
        sets = self._sense_tables(record, skip_any=True) or self._sense_tables(record)
        common = set.intersection(*sets) if sets else set()
        return next(iter(common)) if len(common) == 1 else None

    def _tables(self, record: dict, options: PromptOptions) -> list[str]:
        everything = list(self.schema.tables)
        if options.schema == "full":
            return everything
        main = self.main_table(record)
        wanted = {main} if main else set().union(*self._sense_tables(record))
        return [t for t in everything if t in wanted] or everything

    # ---- B7: evidence ----------------------------------------------------------------

    @staticmethod
    def _about_blocks(record: dict, main: str | None) -> bool:
        """A question that says "block" and names no address or token, with no sense of another
        table than transactions ("Block nào có nhiều giao dịch nhất", "mỗi block chứa bao nhiêu
        giao dịch"): the model reads the blocks table, so its time is on `timestamp`."""
        return (
            main in (None, "transactions")
            and not any(m["type"] != "nil" for m in record["mentions"])
            and BLOCK_WORD.search(fold(record["question"])) is not None
        )

    def evidence(self, record: dict, *, linked: bool = True) -> list[str]:
        """The lines of the evidence block (proposed-method.md §5), with placeholders.

        Not `linked` (the baselines): no line describes what a name is, and every placeholder
        becomes <addresses of "the name"> (`_labels`), a token's decimals <decimals of "...">.
        A NIL name is a name too, since nothing was looked up (`_names_unlinked`): it gets a
        line of its own, is merged with no other name, and fills an address filter only when no
        other name does."""
        res = self.linker.resources
        if not linked:
            record = _names_unlinked(record)
        main = self.main_table(record)
        lines = [f"-- Table: {main}"] if main else []
        addressed = _distinct([m for m in record["mentions"] if m["type"] in ADDRESS_MENTIONS])
        if not addressed:
            addressed = _distinct([m for m in record["mentions"] if m["type"] == NIL_NAME])
        tokens = _distinct([m for m in record["mentions"] if m["type"] == "token"])
        decimals = None
        if tokens:
            decimals = (
                res.tokens[tokens[0]["target"]]["decimals"] if linked else _decimals_of(tokens[0])
            )
        # "Tether USD và USD Coin": {E3} stands for both, and the evidence filters on it. Each
        # token keeps its own {E1} only for a CASE on decimals that differ (_decimals_each).
        part_of = {e: name for name, group in merged_placeholders(record).items() for e in group}
        own = set()
        if (
            linked
            and len({res.tokens[m["target"]]["decimals"] for m in tokens}) > 1
            and any(
                "{decimals}" in (res.senses[p["sense_id"]]["expression"] or "")
                for p in record["properties"]
            )
        ):
            own = {m["placeholder"] for m in tokens}
        seen = set()
        for m in record["mentions"]:
            key = m.get("placeholder") or m["target"]
            if m["type"] != "nil" and key not in seen:
                seen.add(key)
                if not linked and m["type"] not in ("literal_address", NIL_NAME):
                    continue
                described = self._describe(m, record)
                if key in part_of:  # no {E1} of its own, which the query would have to use
                    if key not in own:
                        described = described.removeprefix(f"{{{key}}} = ")
                    described += f", part of {{{part_of[key]}}}"
                lines.append(f'-- "{m["text"]}": {described}')

        ranking = RANKING.search(fold(record["question"])) is not None
        for p in record["properties"]:
            sense = res.senses[p["sense_id"]]
            target = tokens if sense["applies_to"] in ("token", "nft") else addressed
            expression = sense["expression"]
            if not linked:  # no number to write: POWER(10, <decimals of "USDT">)
                expression = expression.replace("1e{decimals}", "POWER(10, {decimals})")
                if not tokens:  # "Lượng token Zorblux": a NIL name, no token mention
                    expression = expression.replace("{decimals}", NO_TOKEN_DECIMALS)
            if "{E}" in expression and not target:
                # "20 ví gửi nhiều giao dịch nhất": no address to filter on.
                lines.append(f'-- "{p["text"]}": {_unbound(expression, ranking)}')
                continue
            several = len(target) > 1 and "{E}" in expression
            if several:  # "Tether USD và USD Coin": any of them
                expression = _bind_many(expression, target, part_of)
            else:
                if len(tokens) > 1 and "{decimals}" in expression:
                    expression = (_decimals_each(expression, tokens, res.tokens) if linked
                                  else _decimals_each_unlinked(expression, tokens))  # fmt: skip
                expression = _bind(expression, target[0] if target else None, decimals)
            if main in TIME_COLUMN:  # "mỗi ngày" of blocks: CAST(timestamp AS DATE)
                expression = expression.replace("block_timestamp", TIME_COLUMN[main])
            notes = []
            if sense["kind"] == "measure" and sense["unit"]:
                notes.append(f"unit: {UNITS_EN.get(sense['unit'], sense['unit'])}")
            if sense.get("evidence_hint"):
                notes.append(sense["evidence_hint"])
            if several and " OR " in expression:
                notes.append("keep the parentheses")
            if several and sum(m["type"] == NIL_NAME for m in target) > 1:
                # Nothing says which of the names is a token ("Zorblux token ... to Qwertyfoo").
                notes.append("leave out a name that is a token")
            if notes:
                expression += f" ({'; '.join(notes)})"
            if p["implicit"]:
                said = IMPLICIT_TEXT.get(p["sense_id"], p["sense_id"])
                lines.append(f"-- (implied: {said}) {expression}")
            else:
                lines.append(f'-- "{p["text"]}": {expression}')
        if len(tokens) > 1 and any(p["sense_id"] == "of_token" for p in record["properties"]):
            lines.append(
                "-- Several tokens: SELECT token_address and GROUP BY token_address too, "
                "one row per token"
            )

        column = TIME_COLUMN.get(main, "block_timestamp")
        if self._about_blocks(record, main):
            column = TIME_COLUMN["blocks"]
        time = record["time"]
        if time:
            start, end = (time[k].replace("T", " ") for k in ("start", "end"))
            lines.append(
                f"-- \"{time['text']}\": {column} >= TIMESTAMP '{start}' "
                f"AND {column} < TIMESTAMP '{end}'"
            )
        else:
            lines.append(f"-- No time range: use all rows (the data holds {self.period} only).")
        for w in record["warnings"]:
            if w.startswith("open_address_set:") and linked:
                lines.append(
                    "-- Warning: only the known addresses of this entity are listed; "
                    "the answer is a lower bound."
                )
            elif w == "time_outside_data:part":
                lines.append(
                    f"-- Warning: the data holds {self.period} only; the rows of this time range "
                    "outside it are missing."
                )
        if not linked:
            labels = self._labels(record)
            lines = [PLACEHOLDER_RE.sub(lambda g: labels[g[1]], line) for line in lines]
        return lines

    def _labels(self, record: dict) -> dict[str, str]:
        """{E1: '<addresses of "Uniswap">'} for every placeholder of a record, merged ones too:
        what the baselines write instead of a placeholder. A class keeps its convention (the top
        N members by calls), which is no knowledge of the entities."""
        inner: dict[str, str] = {}
        for m in record["mentions"]:
            name = m.get("placeholder")
            if not name or name in inner:
                continue
            if m["type"] == "class":
                ranked = self._ranked_by(self.linker.rank_window(record))
                top = "member" if m["top_n"] == 1 else f"{m['top_n']} members"
                inner[name] = f'the top {top} of "{m["text"]}" {ranked}'
            else:
                inner[name] = f'"{m["text"]}"'
        for name, group in merged_placeholders(record).items():
            inner[name] = " and ".join(inner[g] for g in group)
        return {name: f"<addresses of {text}>" for name, text in inner.items()}

    def _ranked_by(self, window: tuple[date, date] | None) -> str:
        """How class members were ranked: "by calls in September" for all of a one-month
        database (the text of the September experiments), else the period or the range."""
        if window:
            start, end = window
            return f"by calls from {start} to {end - timedelta(days=1)}"
        data = self.linker.resources.data_window
        if (data.end - timedelta(days=1)).replace(day=1) == data.start.replace(day=1):
            return f"by calls in {MONTH_NAMES[data.start.month - 1]}"
        return f"by calls in {self.period}"

    def _describe(self, m: dict, record: dict) -> str:
        res = self.linker.resources
        ph = "{" + m["placeholder"] + "}" if m.get("placeholder") else None
        if m["type"] == "literal_address":
            return "an address typed in the question, used as a literal"
        if m["type"] == NIL_NAME:
            return "a name in the question"
        if m["type"] == "token":
            t = res.tokens[m["target"]]
            return (
                f"{ph} = the contract of the token {t['name']} ({t['symbol']}), "
                f"decimals {t['decimals']}"
            )
        if m["type"] == "address":
            name, owner, is_contract = self.address_names.get(m["target"], (m["text"], None, None))
            kind = "contract" if is_contract else "wallet"
            of = f" of {res.entities[owner]['name']}" if owner in res.entities else ""
            return f'{ph} = the {kind} named "{name}"{of}'
        if m["type"] == "entity":
            e = res.entities[m["target"]]
            n = len(res.addresses_of(m["target"]))
            classes = f"; {', '.join(e['classes'])}" if e["classes"] else ""
            closed = "all" if e["address_set"] == "closed" else "the known"
            return f"{ph} = {closed} {n} addresses of {e['name']} ({e['kind']}{classes})"
        c = res.classes[m["target"]]
        window = self.linker.rank_window(record)
        members = self.linker.class_members(m["target"], m["top_n"], window)
        names = ", ".join(res.entities[eid]["name"] for eid, _ in members)
        n = len({a for _, addresses in members for a in addresses})
        why = (
            "N = 5 since the question gives no number"
            if m.get("top_n_source") == "default"
            else f"N = {m['top_n']} as asked"
        )
        return (
            f"{ph} = the {n} addresses of the top {m['top_n']} members of the class "
            f'"{c["name_en"]}" {self._ranked_by(window)} ({why}): {names}'
        )


def _names_unlinked(record: dict) -> dict:
    """The record as the baselines see it: a NIL name is a name like the others, of type
    NIL_NAME with a placeholder of its own after those of the record, since nothing was looked
    up. Mentions of one text share it."""
    if not any(m["type"] == "nil" for m in record["mentions"]):
        return record
    used = [int(m["placeholder"][1:]) for m in record["mentions"] if m.get("placeholder")]
    following = max(used, default=0) + 1
    names: dict[str, str] = {}
    mentions = []
    for m in record["mentions"]:
        if m["type"] == "nil":
            if m["text"] not in names:
                names[m["text"]] = f"E{following}"
                following += 1
            m = m | {"type": NIL_NAME, "target": None, "placeholder": names[m["text"]]}
        mentions.append(m)
    return record | {"mentions": mentions}


def _decimals_of(mention: dict) -> str:
    return f'<decimals of "{mention["text"]}">'


def _decimals_each_unlinked(expression: str, mentions: list[dict]) -> str:
    """_decimals_each of the baselines, which do not know whether the decimals agree."""
    cases = " ".join(
        f"WHEN token_address IN {{{m['placeholder']}}} THEN POWER(10, {_decimals_of(m)})"
        for m in mentions
    )
    return expression.replace("POWER(10, {decimals})", f"(CASE {cases} END)")


def _distinct(mentions: list[dict]) -> list[dict]:
    """One mention per placeholder (or target), in question order."""
    seen, out = set(), []
    for m in mentions:
        key = m.get("placeholder") or m["target"]
        if key not in seen:
            seen.add(key)
            out.append(m)
    return out


def _unbound(expression: str, ranking: bool) -> str:
    """The evidence of an address filter when the question names no address: a ranking groups
    by the column ("ví nào gửi nhiều nhất": one row per from_address), else there is no filter."""
    one = ONE_COLUMN_FILTER.fullmatch(expression)
    if one and ranking:
        return f"no address is named: one row per {one[1]}, GROUP BY {one[1]}"
    columns = sorted(set(ONE_COLUMN_FILTER.findall(expression)))
    return f"no address is named: no filter on {' or '.join(columns)}"


def _bind_many(expression: str, mentions: list[dict], part_of: dict[str, str]) -> str:
    """A filter on several mentions: the merged placeholder of the named ones (IN {E3}) and one
    list of the typed addresses (IN ('0x…', '0x…')), joined with OR only when both occur.
    Neither IN ({E1}, {E2}), which the model writes IN {E1}, {E2} (PLACEHOLDER_RULE says {E1}
    brings its own parentheses), nor an OR per mention, whose parentheses it drops."""
    parts = []
    named = list(dict.fromkeys(part_of.get(m["placeholder"], m["placeholder"])
                               for m in mentions if m.get("placeholder")))  # fmt: skip
    # One merged placeholder when the linker linked them; the baselines' NIL names stay apart.
    for name in named:
        parts.append(_bind(expression, {"type": "merged", "placeholder": name}, None))
    typed = [m for m in mentions if m["type"] == "literal_address"]
    if len(typed) == 1:
        parts.append(_bind(expression, typed[0], None))
    elif typed:
        items = ", ".join(f"'{m['target']}'" for m in typed)
        parts.append(expression.replace("IN {E}", f"IN ({items})"))
    return parts[0] if len(parts) == 1 else "(" + " OR ".join(parts) + ")"


def _decimals_each(expression: str, mentions: list[dict], tokens: dict[str, dict]) -> str:
    """The decimals of several tokens: one number when they agree, else a CASE on the token."""
    places = {tokens[m["target"]]["decimals"] for m in mentions}
    if len(places) == 1:
        return expression.replace("{decimals}", str(places.pop()))
    cases = " ".join(
        f"WHEN token_address IN {{{m['placeholder']}}} THEN 1e{tokens[m['target']]['decimals']}"
        for m in mentions
    )
    return expression.replace("1e{decimals}", f"(CASE {cases} END)")


def _bind(expression: str, mention: dict | None, decimals: int | None) -> str:
    """Fill {E} and {decimals} of a sense; a typed address is compared with =."""
    if decimals is not None:
        expression = expression.replace("{decimals}", str(decimals))
    if mention is None:
        return expression
    if mention["type"] == "literal_address":
        return expression.replace("IN {E}", f"= '{mention['target']}'")
    return expression.replace("{E}", "{" + mention["placeholder"] + "}")
