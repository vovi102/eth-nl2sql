"""Baseline A3: candidate names of the knowledge base by string match alone, as CodeS and CHESS
retrieve database values for a question.

The index holds every alias of link.entity_aliases (entities, wallets, classes, tokens) and every
symbol and name of link.token_stats. For each n-gram of 1 to MAX_NGRAM words of the question (the
words and normal form of B1, `tokenize`), an exact match of the index is a candidate, and so are the
PER_SPAN other names closest by rapidfuzz ratio, at least CUTOFF (n-grams of FUZZY_MIN_CHARS
characters or more). Like the linker's exact lookup, a class alias also matches the question's words
made singular (`singular`: "bridges", "L2s"). What the linker adds is left out: no activity prior,
no type hint, no type words, no NIL. The only filter is a list of common function words of English
and Vietnamese (`FUNCTION_WORDS`), so that "of" or "the" alone is not looked up; it holds no
multi-word or domain name, but 8 one-word token names are function words too (ai, cho, in, la, now,
on, they, up): A3 never finds those alone, none is a mention of dev or test. An n-gram made only of
function words or only of digits is not looked up; one that starts or ends with a function word is
looked up exactly ("the mixer", "chợ NFT") but not fuzzily, as in the linker. A class alias matched
through the singular is shown as exact, as the linker counts it.

The names are ranked by match score, then by the words of the question they cover (longer first),
then by how many targets share them (fewer first, as an IDF would), and at most MAX_NAMES are kept.
A name shared by many targets shows the first MAX_TARGETS of them in (type, id) order (address,
class, entity, token) and their number.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from importlib.metadata import version

from rapidfuzz import fuzz, process

from eth_nl2sql.linking.linker import singular, tokenize
from eth_nl2sql.linking.resources import LinkingResources

MAX_NGRAM = 5
CUTOFF = 80  # rapidfuzz ratio
PER_SPAN = 5  # fuzzy names per n-gram
MAX_NAMES = 10  # names in the prompt
MAX_TARGETS = 3  # targets shown per name (addresses cost about 20 tokens each)
FUZZY_MIN_CHARS = 3  # shorter n-grams are matched exactly only

# Function words only, in the normal form of alias_norm (lower case, no accents, đ as d).
FUNCTION_WORDS = frozenset(
    """
    a about above after all an and any are as at be been before being below between both but by
    can could did do does doing down during each few for from further had has have having he her
    here hers him his how i if in into is it its itself just me more most my no nor not now of off
    on once only or other our ours out over own same she should so some such than that the their
    theirs them then there these they this those through to too under until up very was we were
    what when where which while who whom why will with would you your yours per vs via
    va cua la co cac nhung nao gi bi duoc cho voi tu den toi tren duoi trong ngoai hay hoac
    thi ma mot nay kia ay do de khi neu vi nen roi da se dang con chua cung van rat nhu ve o
    bao nhieu ai the sao ra vao len xuong lai qua nhat hon
    """.split()
)


@dataclass(frozen=True)
class Candidate:
    text: str  # the words of the question
    name: str  # the alias_norm (or normalized token symbol / name) matched
    score: float  # rapidfuzz ratio, 100 for an exact match
    words: int  # n-gram length
    targets: tuple[tuple[str, str], ...]  # (target_type, target_id), sorted

    def line(self) -> str:
        shown = self.targets[:MAX_TARGETS]
        by_type: dict[str, list[str]] = {}
        for kind, target in shown:
            by_type.setdefault(kind, []).append(target)
        parts = [f"{kind} {', '.join(ids)}" for kind, ids in by_type.items()]
        more = len(self.targets) - len(shown)
        if more:
            parts.append(f"and {more:,} more with this name")
        match = "exact" if self.score >= 100 else f"similarity {self.score:.0f}"
        return f'-- "{self.text}" ~ "{self.name}" ({match}): {"; ".join(parts)}'


class Retriever:
    """String-match candidates over the names of the knowledge base (baseline A3)."""

    def __init__(self, resources: LinkingResources) -> None:
        names: dict[str, set[tuple[str, str]]] = {}
        for norm, targets in resources.aliases.items():
            names.setdefault(norm, set()).update((t.type, t.id) for t in targets)
        for norm, addresses in resources.tokens_by_norm.items():
            names.setdefault(norm, set()).update(("token", a) for a in addresses)
        self.names = {n: tuple(sorted(t)) for n, t in names.items() if n}
        self.choices = sorted(n for n in self.names if len(n) >= FUZZY_MIN_CHARS)
        # class aliases by their words made singular, as the linker looks them up
        self.class_names: dict[str, set[str]] = {}
        for norm, targets in resources.aliases.items():
            if norm and any(t.type == "class" for t in targets):
                key = " ".join(singular(w) for w in norm.split())
                self.class_names.setdefault(key, set()).add(norm)

    def candidates(self, question: str) -> list[Candidate]:
        words = tokenize(question)
        best: dict[str, Candidate] = {}
        for i in range(len(words)):
            for j in range(i + 1, min(i + MAX_NGRAM, len(words)) + 1):
                ws = words[i:j]
                if all(w.norm in FUNCTION_WORDS for w in ws) or any(not w.norm for w in ws):
                    continue
                key = " ".join(w.norm for w in ws)
                if re.fullmatch(r"[\d ]+", key):
                    continue  # numbers and dates are the evidence's
                text = " ".join(question[ws[0].start : ws[-1].end].split())
                found = [(key, 100.0)] if key in self.names else []
                plural = " ".join(singular(w.norm) for w in ws)
                found += [(n, 100.0) for n in sorted(self.class_names.get(plural, ())) if n != key]
                edge = ws[0].norm in FUNCTION_WORDS or ws[-1].norm in FUNCTION_WORDS
                if len(key) >= FUZZY_MIN_CHARS and not edge:  # "bridges" is a token: fuzzy too
                    found += [
                        (name, score)
                        for name, score, _ in process.extract(
                            key, self.choices, scorer=fuzz.ratio, score_cutoff=CUTOFF,
                            limit=PER_SPAN + 1,
                        )
                        if name != key
                    ][:PER_SPAN]  # fmt: skip
                for name, score in found:
                    c = Candidate(text, name, score, j - i, self.names[name])
                    if name not in best or _rank(c) < _rank(best[name]):
                        best[name] = c
        return sorted(best.values(), key=_rank)[:MAX_NAMES]

    def index_sha256(self) -> str:
        """A digest of the index (names and their targets): the database's token_stats too."""
        rows = json.dumps(sorted(self.names.items()), separators=(",", ":")).encode()
        return hashlib.sha256(rows).hexdigest()

    def block(self, question: str) -> list[str]:
        """The lines of the prompt's Candidates block (empty when nothing matches)."""
        return [c.line() for c in self.candidates(question)]


def settings(retriever: Retriever | None = None) -> dict:
    """The constants of the retrieval, for the meta file of a prompt run; with the retriever, the
    size and digest of its index too."""
    out = {"max_ngram": MAX_NGRAM, "cutoff": CUTOFF, "per_span": PER_SPAN,
           "max_names": MAX_NAMES, "max_targets": MAX_TARGETS,
           "fuzzy_min_chars": FUZZY_MIN_CHARS, "scorer": "rapidfuzz.fuzz.ratio",
           "rapidfuzz": version("rapidfuzz"),
           "function_words_sha256": hashlib.sha256(
               " ".join(sorted(FUNCTION_WORDS)).encode()).hexdigest()}  # fmt: skip
    if retriever is not None:
        out |= {"names": len(retriever.names), "index_sha256": retriever.index_sha256()}
    return out


def _rank(c: Candidate) -> tuple:
    return (-c.score, -c.words, len(c.targets), c.name)
