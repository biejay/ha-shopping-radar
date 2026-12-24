"""Find products with similar names, so the AI only compares likely duplicates.

Names from receipts are cut off, abbreviated and run together ("Toilettenpap.",
"Soft ChunkyCook", "Hähn.MiniSteaks BBQ"). Two names count as similar when most
of their letters sit in words that match: equal, one the start of the other
(cut off), one the end of the other (German compounds: "Wasser" and
"Mineralwasser") or the same word with a small typo ("Crossaint", "Croissant").
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Sequence
from difflib import SequenceMatcher

from .matching import LABEL_STOPWORDS

# Two products whose names reach this score land in the same group.
GROUP_SIMILARITY = 0.6
# Keeps chains like "Milch" - "Milchreis" - "Reis" from growing into one big group.
MAX_GROUP_SIZE = 6

_FOLD = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
# "ChunkyCook" -> "Chunky Cook", "XXLHähn" -> "XXL Hähn"
_RE_CAMEL = re.compile(r"(?<=[a-zäöüß])(?=[A-ZÄÖÜ])|(?<=[A-ZÄÖÜ])(?=[A-ZÄÖÜ][a-zäöüß])")
_RE_SPLIT = re.compile(r"[^a-z0-9]+")
_MIN_TOKEN = 3
_MIN_PREFIX = 4  # "Toilettenpap." is the start of "Toilettenpapier"
_MIN_SUFFIX = 5  # "Wasser" is the end of "Mineralwasser"
_MIN_TYPO = 6  # only longer words are compared letter by letter
_TYPO_RATIO = 0.8
_COMPACT_PREFIX = 6  # "Soft Chunky Co" is the start of "Soft ChunkyCook"
_COMPACT_PREFIX_SCORE = 0.85
# A key shared by this many products tells nothing apart; skipping it keeps
# very long lists fast (similar names nearly always share another key).
_MAX_BLOCK = 150


def fold_name(text: str) -> str:
    """Lower-case name with umlauts written out and run-together words separated."""
    spaced = _RE_CAMEL.sub(" ", unicodedata.normalize("NFC", text or ""))
    folded = unicodedata.normalize("NFKD", spaced.casefold().translate(_FOLD))
    return "".join(c for c in folded if not unicodedata.combining(c))


def name_tokens(text: str) -> list[str]:
    """Lower-case words of a product name, umlauts written out, numbers and short words left out."""
    return [
        w for w in _RE_SPLIT.split(fold_name(text)) if len(w) >= _MIN_TOKEN and not w.isdigit()
    ]


def _token_credit(a: str, b: str) -> int:
    """How many letters of two words count as matching."""
    if a == b:
        return len(a)
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    if len(short) >= _MIN_PREFIX and long_.startswith(short):
        return len(short)
    if len(short) >= _MIN_SUFFIX and long_.endswith(short):
        return len(short)
    if len(short) >= _MIN_TYPO and a[0] == b[0]:
        ratio = SequenceMatcher(None, a, b).ratio()
        if ratio >= _TYPO_RATIO:
            return int(len(short) * ratio)
    return 0


def name_similarity(a: Sequence[str], b: Sequence[str]) -> float:
    """Similarity of two names given as name_tokens(), from 0 to 1."""
    if not a or not b:
        return 0.0
    compact_a, compact_b = "".join(a), "".join(b)
    if compact_a == compact_b:
        return 1.0
    matched_a = sum(max(_token_credit(x, y) for y in b) for x in a)
    matched_b = sum(max(_token_credit(x, y) for x in a) for y in b)
    score = (matched_a + matched_b) / (len(compact_a) + len(compact_b))
    short, long_ = sorted((compact_a, compact_b), key=len)
    if len(short) >= _COMPACT_PREFIX and long_.startswith(short):
        score = max(score, _COMPACT_PREFIX_SCORE)
    return score


def _block_keys(tokens: Sequence[str]) -> set[str]:
    """Keys of which two names must share one to be compared at all."""
    keys: set[str] = set()
    for tok in tokens:
        if len(tok) >= _MIN_PREFIX:
            keys.add("p:" + tok[:_MIN_PREFIX])
        if len(tok) >= _MIN_SUFFIX:
            keys.add("s:" + tok[-_MIN_SUFFIX:])
        if len(tok) >= _MIN_TYPO:
            keys.add("t:" + tok[:3])
    return keys


def similar_name_groups(
    labels: Sequence[Sequence[str]],
    *,
    threshold: float = GROUP_SIMILARITY,
    max_size: int = MAX_GROUP_SIZE,
) -> list[list[int]]:
    """Group products by similar names.

    ``labels`` holds, per product, all names it is known by (display name and
    spellings). Returns groups of at least two product indexes; products without
    a similar partner are left out. The most similar pairs are joined first, and
    a group never grows beyond ``max_size``.
    """
    token_sets = [
        [toks for toks in {tuple(name_tokens(label)) for label in names} if toks]
        for names in labels
    ]

    blocks: dict[str, set[int]] = defaultdict(set)
    for idx, names in enumerate(token_sets):
        for toks in names:
            for key in _block_keys(toks):
                blocks[key].add(idx)

    candidates: set[tuple[int, int]] = set()
    for members in blocks.values():
        if len(members) > _MAX_BLOCK:
            continue
        ordered = sorted(members)
        for pos, first in enumerate(ordered):
            for second in ordered[pos + 1 :]:
                candidates.add((first, second))

    edges: list[tuple[float, int, int]] = []
    for first, second in candidates:
        score = max(
            name_similarity(a, b) for a in token_sets[first] for b in token_sets[second]
        )
        if score >= threshold:
            edges.append((score, first, second))
    edges.sort(key=lambda edge: (-edge[0], edge[1], edge[2]))

    parent = list(range(len(labels)))
    size = [1] * len(labels)

    def _root(idx: int) -> int:
        while parent[idx] != idx:
            parent[idx] = parent[parent[idx]]
            idx = parent[idx]
        return idx

    for _score, first, second in edges:
        root_a, root_b = _root(first), _root(second)
        if root_a == root_b or size[root_a] + size[root_b] > max_size:
            continue
        if root_b < root_a:
            root_a, root_b = root_b, root_a
        parent[root_b] = root_a
        size[root_a] += size[root_b]

    grouped: dict[int, list[int]] = defaultdict(list)
    for idx in range(len(labels)):
        grouped[_root(idx)].append(idx)
    return sorted((g for g in grouped.values() if len(g) > 1), key=lambda g: g[0])


# Words that make a different variety of the same product. The AI is told not to
# merge across them; this check makes sure it cannot.
_VARIETY_PREFIXES = {
    "veg": "vegan",  # vegan, vegane, Veg., vegetarisch
    "laktosefr": "lactose-free",
    "lactosefr": "lactose-free",
    "alkoholfr": "alcohol-free",
    "glutenfr": "gluten-free",
    "light": "light",
    "zero": "zero",
}
_RE_PERCENT = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")
# Non-food articles on receipts carry an article number ("Reinigungsbü-0478997").
_RE_ARTICLE_NO = re.compile(r"\d{5,}")


def variety_marks(labels: Sequence[str]) -> tuple[frozenset[str], frozenset[str]]:
    """Variety words (vegan, light, ...) and numbers (fat level, article number) of a product."""
    markers: set[str] = set()
    percents: set[str] = set()
    for label in labels:
        percents.update("#" + num for num in _RE_ARTICLE_NO.findall(label or ""))
        for tok in name_tokens(label):
            for prefix, marker in _VARIETY_PREFIXES.items():
                if tok.startswith(prefix):
                    markers.add(marker)
        percents.update(
            format(float(m.replace(",", ".")), "g") for m in _RE_PERCENT.findall(label or "")
        )
    return frozenset(markers), frozenset(percents)


def _words_match(a: str, b: str) -> bool:
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    # "Kir." for "Kirsch": on receipts even three letters can be an abbreviation
    return _token_credit(a, b) > 0 or long_.startswith(short)


def _own_attribute_on_both_sides(first: Sequence[str], second: Sequence[str]) -> bool:
    """Same base, but each name has a word of its own: "Cookies White" / "Cookies Hazel"."""
    a = [t for t in first if t not in LABEL_STOPWORDS]
    b = [t for t in second if t not in LABEL_STOPWORDS]
    if not any(_words_match(x, y) for x in a for y in b):
        return False  # nothing in common: a synonym is for the AI to judge
    own_a = any(len(x) >= _MIN_PREFIX and not any(_words_match(x, y) for y in b) for x in a)
    own_b = any(len(y) >= _MIN_PREFIX and not any(_words_match(x, y) for x in a) for y in b)
    return own_a and own_b


def different_variety(first: Sequence[str], second: Sequence[str]) -> bool:
    """True if two products (given by all their names) are different varieties.

    For example vegan and not vegan, 1,5 % and 3,5 % fat, or the same base with a
    different flavour ("Farmer Cookies White" / "Farmer Cookies Hazel"). A mark
    on one side only decides nothing ("H-Milch" and "H-Milch 3,5%").
    """
    markers_a, percents_a = variety_marks(first)
    markers_b, percents_b = variety_marks(second)
    if markers_a != markers_b:
        return True
    # Percentages and article numbers: different on both sides, never the same product.
    for kind in ("#", ""):
        own_a = {p for p in percents_a if p.startswith("#") == (kind == "#")}
        own_b = {p for p in percents_b if p.startswith("#") == (kind == "#")}
        if own_a and own_b and not own_a & own_b:
            return True
    # Only if every spelling of one differs from every spelling of the other.
    tokens_a = [name_tokens(label) for label in first if name_tokens(label)]
    tokens_b = [name_tokens(label) for label in second if name_tokens(label)]
    return bool(tokens_a and tokens_b) and all(
        _own_attribute_on_both_sides(x, y) for x in tokens_a for y in tokens_b
    )


def name_fits(candidate: str, target: Sequence[str], names: Sequence[str]) -> bool:
    """True if a display name proposed by the AI may replace the target's name.

    It must stay close to the target (not "Milch" for "Müller Milchreis Kirsch")
    and must not bring in words none of the merged names has.
    """
    cand = name_tokens(candidate)
    if not cand:
        return False
    known = [tok for label in names for tok in name_tokens(label)]
    if not all(any(_words_match(c, k) for k in known) for c in cand):
        return False
    return any(
        name_similarity(cand, toks) >= GROUP_SIMILARITY
        for toks in (name_tokens(label) for label in target)
        if toks
    )
