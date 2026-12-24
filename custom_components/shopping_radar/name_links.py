"""Connect names on the shopping list with the products known from receipts.

A receipt says "Bauernhof Markenbutter", the list says "Butter". Without a link both are products
of their own: the suggestion does not notice that butter is on the list already, and checking it
off starts a second history. The same happened to products the user had renamed.

This module finds likely partners for the user to choose from, applies and reverts the answers and
makes a name given to a product count for it. It works on the plain store data and needs no Home
Assistant.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from difflib import SequenceMatcher
from typing import Any

from .const import RECENT_DAYS
from .forecast import ItemForecast
from .matching import (
    LABEL_STOPWORDS,
    lemmatize_token,
    normalize_and_extract,
    resolve_canonical_key,
)
from .name_groups import fold_name, variety_marks

MAX_CANDIDATES = 4
# How well a name has to fit. Without receipts both names come from the same person,
# so only near-certain doubles are worth a question.
MIN_SCORE = 0.6
MIN_SCORE_LIST_ONLY = 0.8
# Bought this often under its own name on a list without receipts: a product of its own.
ESTABLISHED_DAYS = 3

MAX_GIVEN_NAME_LEN = 30
MAX_GIVEN_NAME_WORDS = 3


def name_key(name: str) -> str:
    """Product key an entry with this name gets on the list."""
    return normalize_and_extract(name).canonical_key if (name or "").strip() else ""


# --------------------------------------------------------------------------------------
# A name given to a product counts for this product
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class NameResult:
    """What happened to a name given to a product.

    linked: entries with this name count for the product from now on
    joined: the same, and purchases recorded under that name so far count as well
    same:   nothing to do, the name leads to the product anyway
    taken:  another product (``other``) has this name; the user has to decide
    none:   the name was removed
    """

    status: str
    other: str | None = None


def _sources_by_key(purchases: Iterable[dict[str, Any]], aliases: dict[str, str]) -> dict[str, set]:
    sources: dict[str, set] = defaultdict(set)
    for rec in purchases:
        if rec.get("status", "active") != "active":
            continue
        key = normalize_and_extract(
            str(rec.get("raw_summary") or ""), rec.get("raw_description")
        ).canonical_key
        if key:
            sources[resolve_canonical_key(key, aliases)].add(rec.get("source") or "auto")
    return sources


def _connect_name(data: dict[str, Any], item_key: str, name: str) -> NameResult:
    """Let entries called ``name`` count for ``item_key`` unless another product owns the name."""
    aliases: dict[str, str] = data.setdefault("aliases", {})
    settings: dict[str, dict[str, Any]] = data.setdefault("item_settings", {})
    key = name_key(name)
    owner = resolve_canonical_key(key, aliases)
    if not key or owner == item_key:
        return NameResult("same")
    if owner != key:
        return NameResult("taken", owner)
    sources = _sources_by_key(data.get("purchases", []), aliases).get(key, set())
    theirs = settings.get(key, {})
    by_hand = theirs.get("ignored") or theirs.get("custom_display_name")
    if sources and (
        "csv" in sources
        or by_hand
        or key in aliases.values()
        or key in data.get("name_links", {})
    ):
        return NameResult("taken", key)
    aliases[key] = item_key
    settings[item_key]["name_key"] = key
    return NameResult("joined" if sources else "linked", key if sources else None)


def _release_name(data: dict[str, Any], item_key: str) -> None:
    """Forget the link made for the previous name, unless something was bought under it."""
    setting = data.get("item_settings", {}).get(item_key, {})
    key = setting.pop("name_key", None)
    aliases: dict[str, str] = data.get("aliases", {})
    if not key or aliases.get(key) != item_key:
        return
    used = any(
        name_key(str(rec.get("raw_summary") or "")) == key
        for rec in data.get("purchases", [])
        if rec.get("status", "active") == "active"
    )
    if not used:
        del aliases[key]


def set_custom_name(data: dict[str, Any], item_key: str, name: str | None) -> NameResult:
    """Give a product a name (or take it away) and connect list entries with that name to it."""
    settings: dict[str, dict[str, Any]] = data.setdefault("item_settings", {})
    cur = settings.setdefault(
        item_key, {"ignored": False, "custom_display_name": None, "snoozed_until": None}
    )
    new = (name or "").strip()[:250] or None
    if new is None or cur.get("name_key") != name_key(new):
        _release_name(data, item_key)
    cur["custom_display_name"] = new
    return _connect_name(data, item_key, new) if new else NameResult("none")


def connect_custom_names(data: dict[str, Any]) -> int:
    """Connect the names given before this existed; returns how many products gained their name.

    Two products may carry the same name. The one bought most often gets it, the other one
    shows up as a question (see find_name_questions).
    """
    aliases: dict[str, str] = data.setdefault("aliases", {})
    named = {
        key: str(setting["custom_display_name"])
        for key, setting in data.get("item_settings", {}).items()
        if setting.get("custom_display_name") and key not in aliases
    }
    days: dict[str, set[str]] = defaultdict(set)
    for rec in data.get("purchases", []):
        key = name_key(str(rec.get("raw_summary") or ""))
        days[resolve_canonical_key(key, aliases)].add(str(rec.get("datum") or "")[:10])
    connected = 0
    for key in sorted(named, key=lambda k: (-len(days.get(k, ())), k)):
        if _connect_name(data, key, named[key]).status in ("linked", "joined"):
            connected += 1
    return connected


# --------------------------------------------------------------------------------------
# Answers to "New on your list: ... Is this ...?"
# --------------------------------------------------------------------------------------


def tidy_list_name(name: str) -> str:
    """A list entry as product name: without notes, question marks and symbols; "" if too long."""
    text = re.sub(r"\([^)]*\)", " ", name or "")
    text = "".join(c for c in text if c.isalnum() or c in " .,-&%'/+")
    text = re.sub(r"\s+", " ", text).strip(" .,-/&+")
    if len(text) > MAX_GIVEN_NAME_LEN or len(text.split()) > MAX_GIVEN_NAME_WORDS:
        return ""
    return text


def undo_name_link(data: dict[str, Any], key: str) -> bool:
    """Take back an answer completely; the question comes back."""
    links: dict[str, dict[str, Any]] = data.setdefault("name_links", {})
    rec = links.pop(key, None)
    if rec is None:
        return False
    if not rec.get("joined"):
        return True
    aliases: dict[str, str] = data.setdefault("aliases", {})
    target = resolve_canonical_key(key, aliases)
    _take_back_given_name(data, target, rec.get("given"))
    aliases.pop(key, None)
    for other in rec["joined"]:
        if other != target and aliases.get(other) == target:
            del aliases[other]
    return True


def _take_back_given_name(data: dict[str, Any], item_key: str, given: str | None) -> None:
    current = data.get("item_settings", {}).get(item_key, {}).get("custom_display_name")
    if given and current == given:
        set_custom_name(data, item_key, None)


def set_name_link(
    data: dict[str, Any],
    key: str,
    name: str,
    item_keys: Sequence[str],
    *,
    own: bool = False,
    shown_name: str | None = None,
    now: str,
) -> str | None:
    """
    Store the answer for a name on the list, replacing an earlier answer.

    ``item_keys`` are the products the name stands for: the first one takes in the name and the
    others. It is called like on the list from then on, unless the user has given it a name or
    ``shown_name`` (what it is called now) is the same. ``own`` marks a product of its own that is
    not asked about again. Returns the key of the product the name now belongs to.
    """
    undo_name_link(data, key)
    aliases: dict[str, str] = data.setdefault("aliases", {})
    links: dict[str, dict[str, Any]] = data.setdefault("name_links", {})
    record: dict[str, Any] = {"name": name, "joined": [], "given": None, "at": now}
    if own:
        links[key] = record
        return None

    joined: list[str] = []
    for item_key in item_keys:
        resolved = resolve_canonical_key(item_key, aliases)
        if resolved != key and resolved not in joined:
            joined.append(resolved)
    if not joined:
        return None
    target = joined[0]
    aliases[key] = target
    for other in joined[1:]:
        aliases[other] = target
    given = tidy_list_name(name)
    if (
        given
        and given != shown_name
        and not data.get("item_settings", {}).get(target, {}).get("custom_display_name")
    ):
        set_custom_name(data, target, given)
        record["given"] = given
    record["joined"] = joined
    links[key] = record
    return target


def separate_alias(data: dict[str, Any], key: str, *, now: str) -> bool:
    """Take a merged name out of its product; it is a product of its own from now on."""
    aliases: dict[str, str] = data.setdefault("aliases", {})
    if key not in aliases:
        return False
    target = resolve_canonical_key(key, aliases)
    links: dict[str, dict[str, Any]] = data.setdefault("name_links", {})
    record = links.get(key, {})
    _take_back_given_name(data, target, record.get("given"))
    aliases.pop(key, None)
    setting = data.get("item_settings", {}).get(target, {})
    if setting.get("name_key") == key:
        del setting["name_key"]
    for other in links.values():
        if key in other["joined"][1:]:
            other["joined"].remove(key)
    links[key] = {"name": record.get("name") or key, "joined": [], "given": None, "at": now}
    return True


# --------------------------------------------------------------------------------------
# Which product could be meant?
# --------------------------------------------------------------------------------------

_RE_WORD = re.compile(r"[a-z0-9]+")
_MIN_WORD = 3
_MIN_PART = 4  # shorter words are only compared as a whole ("Tee", "Eis")
_NEAR_PREFIX = 0.8  # "Toilettenpap" for "Toilettenpapier", but not "Oliven" for "Olivenöl"
_WEAK_WEIGHT = 0.3

# Different words for the same thing.
_SYNONYMS: tuple[tuple[str, ...], ...] = (
    ("Ei", "Eier", "Egg", "Eggs"),
    ("Speck", "Bacon"),
    ("Klopapier", "Toilettenpapier", "WC-Papier"),
    ("Möhre", "Möhren", "Karotte", "Karotten", "Carrot", "Carrots"),
    ("Brokkoli", "Broccoli"),
    ("Hack", "Hackfleisch", "Faschiertes"),
    ("Brötchen", "Semmel", "Semmeln", "Schrippe", "Schrippen"),
    ("Spüli", "Spülmittel", "Geschirrspülmittel"),
    ("Spülmaschinentabs", "Geschirrspültabs", "Spültabs"),
    ("Küchenrolle", "Küchenrollen", "Küchenpapier", "Küchentücher", "Haushaltstücher"),
    ("Müllbeutel", "Müllsäcke", "Abfallbeutel"),
    ("Porree", "Lauch", "Leek"),
    ("Pommes", "Fritten", "Fries"),
    ("Hähnchen", "Huhn", "Hühnchen", "Chicken"),
    ("Rind", "Rinder", "Beef"),
    ("Schwein", "Schweine", "Pork"),
    ("Sahne", "Rahm", "Obers"),
    ("Schokolade", "Schoko", "Schoki", "Chocolate"),
    ("Joghurt", "Jogurt", "Yoghurt", "Yogurt"),
    ("Quark", "Topfen"),
    ("Kartoffel", "Kartoffeln", "Erdapfel", "Erdäpfel"),
    ("Brühe", "Fond", "Bouillon"),
)
# "Hafermilch" at home, "Haferdrink" on the receipt: plant drinks must not be called milk.
_RE_PLANT_DRINK = re.compile(
    r"\b(hafer|soja|mandel|reis|dinkel|erbsen|cashew|haselnuss|oat|soy|almond|rice)"
    r"[ -]?(?:milch|drink|milk)\b"
)
# Words that describe a product but do not say what it is.
_WEAK_WORDS = """
    tk tiefgekühlt gefroren frozen klein kleine kleiner kleines gross grosse grosser grosses mini
    maxi xxl natur nature mild gerieben geraspelt geschnitten gehackt gehackte gemahlen scheiben
    stücke würfel gewürfelt haltbar haltbare jung junge rot rote grün grüne gelb gelbe weiss weisse
    süss süsse classic original still medium sliced grated small large red green yellow white
    vegan vegane veganer veganes veg vegetarisch veggie light zero
"""
_WITH = frozenset({"mit", "with", "in", "aus"})  # what follows is an ingredient, not the product
_FILLER = frozenset("und oder and or fuer for von der die das the ohne".split())


def _stem(word: str) -> str:
    return fold_name(lemmatize_token(word))


_WEAK = frozenset(fold_name(w) for w in (*_WEAK_WORDS.split(), *LABEL_STOPWORDS))
# word -> all words of its group in their base form
_SAME: dict[str, tuple[str, ...]] = {
    word: stems
    for group in _SYNONYMS
    for stems in [tuple(dict.fromkeys(_stem(fold_name(w).replace("-", "")) for w in group))]
    for word in (*(fold_name(w).replace("-", "") for w in group), *stems)
}


@dataclass(frozen=True)
class _Word:
    forms: tuple[str, ...]  # base form, or those of all words that mean the same
    weight: float
    weak: bool
    cut: bool  # abbreviated on the receipt ("Jogh.")
    side: bool  # named after "mit": an ingredient


def _words(name: str) -> tuple[_Word, ...]:
    text = _RE_PLANT_DRINK.sub(r"\1drink", fold_name(name))
    out: list[_Word] = []
    side = False
    for match in _RE_WORD.finditer(text):
        word = match.group()
        dot = text[match.end() : match.end() + 1] == "."
        if word in _WITH or (word == "m" and dot):
            side = bool(out)
            continue
        stem = _stem(word)
        forms = _SAME.get(word) or _SAME.get(stem)
        if word in _FILLER or word.isdigit() or (len(word) < _MIN_WORD and not forms):
            continue
        weak = word in _WEAK
        out.append(
            _Word(
                forms=forms or (stem,),
                weight=len(word) * (_WEAK_WEIGHT if weak else 1.0),
                weak=weak,
                cut=dot,
                side=side,
            )
        )
    return tuple(out)


def _form_credit(a: str, b: str, a_cut: bool, b_cut: bool) -> float:
    if a == b:
        return 1.0
    if len(a) >= _MIN_PART and b.endswith(a):
        return 0.9  # "Butter" in "Markenbutter"
    if a.startswith(b) or b.startswith(a):
        short, long_ = sorted((len(a), len(b)))
        if (b_cut and len(b) < len(a)) or (a_cut and len(a) < len(b)):
            return 0.9 if short >= _MIN_PART else 0.5  # "Jogh." is clear, "Man." is a guess
        if short >= _NEAR_PREFIX * long_:
            return 0.8
        return 0.4 if short >= _MIN_PART else 0.0  # "Butterkekse" are not butter
    if len(b) >= _MIN_PART and a.endswith(b):
        return 0.6  # "Käse" for "Bergkäse"
    if len(a) >= 5 and len(b) >= 5 and a[0] == b[0]:
        ratio = SequenceMatcher(None, a, b).ratio()
        if ratio >= 0.8:
            return ratio * 0.9
    return 0.0


def _credit(mine: _Word, theirs: _Word) -> float:
    """How well a word of the list name fits a word of the product name, 0 to 1."""
    best = max(_form_credit(a, b, mine.cut, theirs.cut) for a in mine.forms for b in theirs.forms)
    return best * 0.5 if theirs.side else best


def _score(mine: Sequence[_Word], theirs: Sequence[_Word]) -> float:
    if not mine or not theirs:
        return 0.0
    credits = [[_credit(x, y) for y in theirs] for x in mine]
    best_mine = [max(row) for row in credits]
    best_theirs = [max(column) for column in zip(*credits, strict=True)]
    core = [c for c, w in zip(best_mine, mine, strict=True) if not w.weak] or best_mine
    covered = sum(c * w.weight for c, w in zip(best_mine, mine, strict=True))
    explained = sum(c * w.weight for c, w in zip(best_theirs, theirs, strict=True))
    return (
        0.5 * max(core)
        + 0.35 * covered / sum(w.weight for w in mine)
        + 0.15 * explained / sum(w.weight for w in theirs)
    )


def _joined_words_match(first: str, second: str) -> bool:
    """The same words in any order, run together or not: "Fladen Brot", "Fladenbrot"."""
    a = _RE_WORD.findall(fold_name(first))
    b = _RE_WORD.findall(fold_name(second))
    joined_a, joined_b = "".join(a), "".join(b)
    return bool(joined_a) and (
        joined_a == joined_b
        or (len(a) == 2 and a[1] + a[0] == joined_b)
        or (len(b) == 2 and b[1] + b[0] == joined_a)
    )


def _block_keys(word: _Word) -> set[str]:
    """Two words can only fit if they share one of these (keeps long lists fast)."""
    return {key for form in word.forms for key in (f">{form[:3]}", f"<{form[-4:]}")}


class _Finder:
    """Finds the products a name on the list could stand for."""

    def __init__(self, products: Sequence[ItemForecast], today: date) -> None:
        self._products = products
        year_ago = (today - timedelta(days=365)).isoformat()
        self._names: list[list[tuple[str, tuple[_Word, ...]]]] = []
        self._marks: list[tuple[frozenset[str], frozenset[str]]] = []
        self._bonus: list[float] = []
        self._blocks: dict[str, set[int]] = defaultdict(set)
        for idx, fc in enumerate(products):
            labels = list(dict.fromkeys([fc.display_name, *fc.raw_variants]))
            names = [(label, _words(label)) for label in labels]
            self._names.append(names)
            self._marks.append(variety_marks(labels))
            lately = sum(d >= year_ago for d in fc.purchase_dates)
            # Of two names that fit equally well, the one bought more often is meant.
            self._bonus.append(0.2 * math.log10(1 + 3 * lately + fc.purchase_days))
            for _label, words in names:
                for word in words:
                    for key in _block_keys(word):
                        self._blocks[key].add(idx)

    def find(self, name: str, own_key: str, min_score: float) -> list[ItemForecast]:
        words = _words(name)
        marks, numbers = variety_marks([name])
        nearby = {i for w in words for key in _block_keys(w) for i in self._blocks.get(key, ())}
        ranked: list[tuple[float, int]] = []
        for idx in nearby:
            if self._products[idx].item_key == own_key:
                continue
            their_marks, their_numbers = self._marks[idx]
            if marks - their_marks or (
                numbers and their_numbers and not numbers & their_numbers
            ):
                continue  # vegan, fat level, ...: a different variety
            score = max(
                1.0 if _joined_words_match(name, label) else _score(words, theirs)
                for label, theirs in self._names[idx]
            )
            if their_marks - marks:
                score -= 0.1  # "Vegane Butter" for "Butter": possible, but not the first guess
            if score >= min_score:
                ranked.append((score + self._bonus[idx], idx))
        ranked.sort(key=lambda r: (-r[0], r[1]))
        return [self._products[idx] for _rank, idx in ranked[:MAX_CANDIDATES]]


def _candidate(fc: ItemForecast) -> dict[str, Any]:
    original = fc.raw_variants[0] if fc.raw_variants else fc.display_name
    return {
        "item_key": fc.item_key,
        "name": fc.display_name,
        "original": original if original != fc.display_name else None,
        "purchase_days": fc.purchase_days,
        "last_purchase": fc.last_purchase,
    }


def find_name_questions(
    *,
    forecasts: Sequence[ItemForecast],
    open_items: Sequence[dict[str, str | None]],
    purchases: Sequence[dict[str, Any]],
    aliases: dict[str, str],
    item_settings: dict[str, dict[str, Any]],
    name_links: dict[str, dict[str, Any]],
    today: date,
) -> list[dict[str, Any]]:
    """
    Names the user should assign, most likely matches first.

    kind "list":      a name on the shopping list that no receipt product has. ``candidates``
                      are the products it could stand for (empty: nothing similar found).
    kind "same_name": two products carry the same name; ``key`` is the one that did not get it.
    """
    by_key = {f.item_key: f for f in forecasts}
    has_receipts = any(f.receipt_days for f in forecasts)

    listed: dict[str, dict[str, Any]] = {}

    def _note(summary: Any, description: Any) -> dict[str, Any] | None:
        parsed = normalize_and_extract(str(summary or ""), description)
        if not parsed.canonical_key:
            return None
        return listed.setdefault(
            parsed.canonical_key, {"name": parsed.clean_display, "on_list": False, "times": 0}
        )

    for item in open_items:
        if entry := _note(item.get("summary"), item.get("description")):
            entry["on_list"] = True
    oldest = (today - timedelta(days=RECENT_DAYS)).isoformat()
    for rec in purchases:
        if rec.get("source") == "csv" or rec.get("status", "active") != "active":
            continue
        if str(rec.get("datum") or "") < oldest:
            continue
        if entry := _note(rec.get("raw_summary"), rec.get("raw_description")):
            entry["times"] += 1

    questions: list[dict[str, Any]] = []
    for item_key, setting in item_settings.items():
        product, name = by_key.get(item_key), str(setting.get("custom_display_name") or "")
        if product is None or product.ignored or not name:
            continue
        key = name_key(name)
        other = by_key.get(resolve_canonical_key(key, aliases))
        if other is None or other.ignored or other.item_key == item_key:
            continue
        if item_key in name_links or (key in name_links and not name_links[key]["joined"]):
            continue
        questions.append(
            {
                "kind": "same_name",
                "key": item_key,
                "name": name,
                "original": _candidate(product)["original"],
                "on_list": False,
                "times": product.purchase_days,
                "candidates": [_candidate(other)],
            }
        )

    finder: _Finder | None = None
    for key, entry in listed.items():
        product = by_key.get(key)
        if key in aliases or key in name_links:
            continue
        if product is not None and (
            product.receipt_days
            or product.ignored
            or (not has_receipts and product.purchase_days >= ESTABLISHED_DAYS)
        ):
            continue
        if finder is None:
            finder = _Finder(
                [
                    f
                    for f in forecasts
                    if not f.ignored
                    and (f.receipt_days or f.purchase_days >= ESTABLISHED_DAYS)
                ],
                today,
            )
        found = finder.find(entry["name"], key, MIN_SCORE if has_receipts else MIN_SCORE_LIST_ONLY)
        if not found and not has_receipts:
            continue
        questions.append(
            {
                "kind": "list",
                "key": key,
                "name": entry["name"],
                "original": None,
                "on_list": entry["on_list"],
                "times": entry["times"],
                "candidates": [_candidate(f) for f in found],
            }
        )
    # What is on the list right now first: that is where a missing link hurts at once.
    questions.sort(
        key=lambda q: (
            not q["candidates"],
            q["kind"] != "same_name",
            not q["on_list"],
            q["name"].casefold(),
        )
    )
    return questions
