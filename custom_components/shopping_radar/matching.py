"""Unified item normalization, quantity extraction, DE/EN stemming, and duplicate matching."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Bracket tags like "[qty:2]"
_RE_QTY_BRACKET = re.compile(r"\[\s*qty\s*:\s*(\d+)\s*\]", re.IGNORECASE)

# Multi-pack weight/volume like "6x1,5l", "6 x 0.5 l", "4x250g" -> captures pack multiplier
_RE_MULTIPACK_UNIT = re.compile(
    r"(?<!\w)(\d{1,2})\s*[x×]\s*\d+(?:[.,]\d+)?\s*(?:kg|g|mg|ml|cl|dl|l|liter)\b",
    re.IGNORECASE,
)

# Standalone weight/volume like "500g", "500 g", "1,5l", "1.5 l", "kg 0,50", "10er", "3-lagig"
_RE_WEIGHT_BEFORE = re.compile(
    r"(?<!\w)(?:kg|g|ml|l)\s+\d+(?:[.,]\d+)?\b",
    re.IGNORECASE,
)
_RE_WEIGHT_AFTER = re.compile(
    r"(?<!\w)\d+(?:[.,]\d+)?\s*(?:kg|g|mg|ml|cl|dl|l|liter|er|lg\.?|-lagig)\b",
    re.IGNORECASE,
)

# Explicit quantity prefixes: "2x Milch", "2 x Milch", "x2 Eier", "× 3 Brötchen"
_RE_LEADING_X_QTY = re.compile(
    r"^\s*(?:(\d{1,2})\s*[x×]|[x×]\s*(\d{1,2}))(?:\s+|(?=[A-Za-zÄÖÜäöüß]))(.+)$",
    re.IGNORECASE,
)

# Explicit quantity suffixes: "Milch 2x", "Eier x2", "Milch (2)", "Milch (2x)"
_RE_TRAILING_PAREN_QTY = re.compile(
    r"^(.+?)\s*\(\s*(?:(\d{1,2})\s*[x×]?|[x×]\s*(\d{1,2}))\s*\)\s*$",
    re.IGNORECASE,
)
_RE_TRAILING_X_QTY = re.compile(
    r"^(.+?)\s+(?:(\d{1,2})\s*[x×]|[x×]\s*(\d{1,2}))\s*$",
    re.IGNORECASE,
)

# Leading bare integer count (1..99) before a word: "2 Milch", "6 Eier"
# Excludes percentages ("3,5% Milch") because of whitespace boundary after digits.
_RE_LEADING_BARE_INT = re.compile(
    r"^\s*(\d{1,2})\s+([A-Za-zÄÖÜäöüß].*)$",
)

# Description quantity patterns (e.g. Bring! description="2", "2x", "2 Packungen", "3 Stück")
_RE_DESC_PURE_QTY = re.compile(
    r"^\s*(?:(\d{1,2})\s*[x×]?|[x×]\s*(\d{1,2}))"
    r"(?:\s*(?:pack|packung|packungen|pck|stk\.?|stück|stueck|st\.?|flasche|flaschen|"
    r"dose|dosen|beutel|karton|kartons|bund|glas|gläser|becher|netz|schale|schalen|"
    r"pkg|packs?|pcs?|pieces?|bottles?|cans?|boxes?|bags?))?\s*$",
    re.IGNORECASE,
)

_RE_CLEAN_PUNCT = re.compile(r"[^\w\säöüß%.,-]+", re.UNICODE)
_RE_WS = re.compile(r"\s+")

# Pure label/packaging tokens that do NOT change what product it is.
# Intentionally excludes distinguishing attributes like vegan, hell, dunkel, laktosefrei, etc.
_LABEL_STOPWORDS: frozenset[str] = frozenset(
    {
        "bio",
        "bioland",
        "demeter",
        "naturland",
        "fairtrade",
        "organic",
        "frisch",
        "frische",
        "frischer",
        "frisches",
        "fresh",
        "lose",
        "pack",
        "packung",
        "packungen",
        "pck",
        "pkg",
        "packs",
        "stk",
        "stück",
        "stueck",
        "st",
        "pcs",
        "pieces",
    }
)

# Public name for other modules (name comparison for the AI scan).
LABEL_STOPWORDS = _LABEL_STOPWORDS

# Irregular / invariant DE & EN grocery base forms (lowercase -> lemma).
_TOKEN_LEMMA: dict[str, str] = {
    # German irregulars, umlaut plurals, and -e/-er/-chen invariants
    "ei": "ei",
    "eier": "ei",
    "apfel": "apfel",
    "äpfel": "apfel",
    "aepfel": "apfel",
    "brötchen": "brötchen",
    "broetchen": "brötchen",
    "radieschen": "radieschen",
    "hähnchen": "hähnchen",
    "haehnchen": "hähnchen",
    "würstchen": "würstchen",
    "wuerstchen": "würstchen",
    "wurst": "wurst",
    "würste": "wurst",
    "wuerste": "wurst",
    "brot": "brot",
    "brote": "brot",
    "käse": "käse",
    "kaese": "käse",
    "butter": "butter",
    "wasser": "wasser",
    "zucker": "zucker",
    "pfeffer": "pfeffer",
    "ingwer": "ingwer",
    "hafer": "hafer",
    "milch": "milch",
    "joghurt": "joghurt",
    "joghurts": "joghurt",
    "reis": "reis",
    "mais": "mais",
    "lachs": "lachs",
    "keks": "keks",
    "kekse": "keks",
    "nuss": "nuss",
    "nüsse": "nuss",
    "nuesse": "nuss",
    "saft": "saft",
    "säfte": "saft",
    "saefte": "saft",
    "pilz": "pilz",
    "pilze": "pilz",
    "kaffee": "kaffee",
    "kaffees": "kaffee",
    "tee": "tee",
    "tees": "tee",
    "kuchen": "kuchen",
    "schinken": "schinken",
    # Distinguishing German adjectives harmonized across gender endings
    "vegan": "vegan",
    "vegane": "vegan",
    "veganer": "vegan",
    "veganes": "vegan",
    "veganen": "vegan",
    "laktosefrei": "laktosefrei",
    "laktosefreie": "laktosefrei",
    "laktosefreier": "laktosefrei",
    "laktosefreies": "laktosefrei",
    "alkoholfrei": "alkoholfrei",
    "alkoholfreie": "alkoholfrei",
    "alkoholfreier": "alkoholfrei",
    "alkoholfreies": "alkoholfrei",
    "glutenfrei": "glutenfrei",
    "glutenfreie": "glutenfrei",
    "glutenfreies": "glutenfrei",
    # English irregulars and common -ie/-oe plurals
    "tomato": "tomato",
    "tomatoes": "tomato",
    "potato": "potato",
    "potatoes": "potato",
    "avocado": "avocado",
    "avocados": "avocado",
    "mango": "mango",
    "mangoes": "mango",
    "mangos": "mango",
    "cookie": "cookie",
    "cookies": "cookie",
    "brownie": "brownie",
    "brownies": "brownie",
    "smoothie": "smoothie",
    "smoothies": "smoothie",
    "loaf": "loaf",
    "loaves": "loaf",
    "leaf": "leaf",
    "leaves": "leaf",
    "cheese": "cheese",
    "cheeses": "cheese",
}


@dataclass(frozen=True)
class ParsedItem:
    """Normalized shopping list entry with extracted quantity."""

    canonical_key: str
    clean_display: str
    quantity: float


def _parse_description_qty(description: str | None) -> float | None:
    """Extract item multiplier from TodoItem.description (used by Bring! etc.)."""
    if not description or not description.strip():
        return None
    desc = description.strip()
    m_multi = _RE_MULTIPACK_UNIT.search(desc)
    if m_multi:
        return float(max(1, int(m_multi.group(1))))
    m = _RE_DESC_PURE_QTY.match(desc)
    if m:
        raw_num = m.group(1) or m.group(2)
        if raw_num:
            val = int(raw_num)
            if 1 <= val <= 99:
                return float(val)
    return None


def _extract_summary_qty_and_text(summary: str) -> tuple[str, float, bool]:
    """Strip explicit quantity markers from summary; return (cleaned_text, qty, explicit_found)."""
    text = summary.strip()
    if not text:
        return "", 1.0, False

    qty = 1.0
    found = False

    # 1) [qty:N] tag
    m_br = _RE_QTY_BRACKET.search(text)
    if m_br:
        qty = float(max(1, int(m_br.group(1))))
        found = True
        text = _RE_QTY_BRACKET.sub(" ", text).strip()

    # 2) Leading "2x ...", "x2 ..."
    if not found:
        m = _RE_LEADING_X_QTY.match(text)
        if m:
            num = m.group(1) or m.group(2)
            qty = float(max(1, int(num)))
            found = True
            text = m.group(3).strip()

    # 3) Trailing "... (2)" / "... (2x)"
    if not found:
        m = _RE_TRAILING_PAREN_QTY.match(text)
        if m:
            num = m.group(2) or m.group(3)
            qty = float(max(1, int(num)))
            found = True
            text = m.group(1).strip()

    # 4) Trailing "... 2x" / "... x2"
    if not found:
        m = _RE_TRAILING_X_QTY.match(text)
        if m:
            num = m.group(2) or m.group(3)
            qty = float(max(1, int(num)))
            found = True
            text = m.group(1).strip()

    # 5) Multi-pack weight/volume like "Wasser 6x1,5l"
    m_mp = _RE_MULTIPACK_UNIT.search(text)
    if m_mp:
        mp_qty = float(max(1, int(m_mp.group(1))))
        if not found:
            qty = mp_qty
            found = True
        cleaned = _RE_MULTIPACK_UNIT.sub(" ", text).strip()
        if cleaned:
            text = cleaned

    # 6) Strip standalone weights/volumes BEFORE checking leading bare integer
    #    so "500 g Hack" strips "500 g" first instead of reading quantity=500!
    stripped_weights = _RE_WEIGHT_BEFORE.sub(" ", text)
    stripped_weights = _RE_WEIGHT_AFTER.sub(" ", stripped_weights)
    stripped_weights = _RE_WS.sub(" ", stripped_weights).strip()
    if stripped_weights:
        text = stripped_weights

    # 7) Leading bare integer like "2 Milch", "4 Brötchen"
    if not found:
        m_bare = _RE_LEADING_BARE_INT.match(text)
        if m_bare:
            val = int(m_bare.group(1))
            rest = m_bare.group(2).strip()
            if 1 <= val <= 99 and rest:
                qty = float(val)
                found = True
                text = rest

    text = _RE_WS.sub(" ", text).strip(" -–—,;:")
    return (text or summary.strip()), qty, found


def _lemmatize_token(token: str) -> str:
    """Reduce a single lowercase DE/EN word token to a canonical stem."""
    if token in _TOKEN_LEMMA:
        return _TOKEN_LEMMA[token]

    # Preserve numbers/percentages like "3,5%" or "1.5%"
    if any(ch.isdigit() for ch in token):
        return token.replace(".", ",")

    if len(token) < 4:
        return token

    # German diminutives ending in -chen / -lein are invariant in plural
    if token.endswith(("chen", "lein")):
        return token

    # Preserve double-e endings ("kaffee", "tee", "see")
    if token.endswith("ees") and len(token) >= 5:
        return token[:-1]
    if token.endswith("ee"):
        return token

    # English consonant + "ies" -> "y" (e.g. strawberries -> strawberry, cherries -> cherry)
    if len(token) >= 5 and token.endswith("ies") and token[-4] not in "aeiouäöü":
        return token[:-3] + "y"

    # English "-oes" -> "-o" (e.g. mangoes -> mango, heroes -> hero)
    if len(token) >= 5 and token.endswith("oes"):
        return token[:-2]

    # German "-eln" / "-ern" plurals (Zwiebeln -> zwiebel, Kartoffeln -> kartoffel, Nudeln -> nudel)
    if len(token) >= 5 and token.endswith(("eln", "ern")):
        return token[:-1]

    # German "-en" plural & feminine "-e" singular unified to shared base:
    # Gurken -> gurk, Gurke -> gurk; Zitronen -> zitron, Zitrone -> zitron; Tomaten/Tomate -> tomat
    if len(token) >= 5 and token.endswith("en"):
        return token[:-2]

    # English / German "-es" / "-s" plurals (Oranges -> orang, Apples -> appl, Avocados -> avocado)
    if len(token) >= 5 and token.endswith("es"):
        base = token[:-2]
        if base in _TOKEN_LEMMA:
            return _TOKEN_LEMMA[base]
        # Words like "oranges" / "apples" share base with "orange" / "apple" after "-e" strip
        return base

    if len(token) >= 4 and token.endswith("s") and not token.endswith("ss"):
        sub = token[:-1]
        if sub in _TOKEN_LEMMA:
            return _TOKEN_LEMMA[sub]
        if len(sub) >= 4 and sub.endswith("e") and not sub.endswith("ee"):
            return sub[:-1]
        return sub

    if len(token) >= 4 and token.endswith("e"):
        return token[:-1]

    return token


def _format_clean_display(cleaned_text: str) -> str:
    """Produce a tidy human-readable product name (preserving user's words without qty clutter)."""
    s = _RE_WS.sub(" ", cleaned_text).strip()
    if not s:
        return cleaned_text
    # Capitalize first character if purely lowercase while keeping existing mixed casing
    if s == s.lower():
        words = [
            w if any(c.isdigit() for c in w) else (w[:1].upper() + w[1:]) for w in s.split(" ")
        ]
        return " ".join(words)
    return s


_RE_SOURCE_SUFFIX = re.compile(
    r"\s*(?:[\(\[\-–—]\s*)?(?:(?:von|from)\s+shopping\s+radar|von\s+einkaufsradar)\s*[\)\]]?\s*$",
    re.IGNORECASE,
)


def normalize_and_extract(summary: str, description: str | None = None) -> ParsedItem:
    """
    Single unified parser for both purchase learning and open-list duplicate detection.

    Extracts quantity (from summary and/or Bring!-style TodoItem.description), strips any
    trailing 'von Shopping Radar' / 'from Shopping Radar' tag, strips non-distinguishing
    packaging/label tokens, preserves distinguishing modifiers (vegan, hell, dunkel, fat
    percentages, etc.), and normalizes DE/EN singular/plural forms.
    """
    raw = _RE_SOURCE_SUFFIX.sub("", (summary or "").strip()).strip()
    if not raw:
        return ParsedItem(canonical_key="", clean_display="", quantity=1.0)

    cleaned_text, qty, explicit_in_summary = _extract_summary_qty_and_text(raw)
    if not explicit_in_summary:
        desc_qty = _parse_description_qty(description)
        if desc_qty is not None:
            qty = desc_qty

    clean_display = _format_clean_display(cleaned_text)

    # Normalize hyphens between letters (e.g. "Bio-Eier" -> "bio eier", keep "H-Milch" -> "h-milch")
    lower = cleaned_text.lower()
    lower = re.sub(r"\b([a-zäöüß]{2,})-([a-zäöüß]{2,})\b", r"\1 \2", lower)
    lower = _RE_CLEAN_PUNCT.sub(" ", lower)

    raw_tokens = [tok.strip(".,;:-_/") for tok in _RE_WS.split(lower) if tok.strip(".,;:-_/")]

    filtered = [t for t in raw_tokens if t not in _LABEL_STOPWORDS]
    active_tokens = filtered if filtered else raw_tokens

    lemmas = [_lemmatize_token(t) for t in active_tokens if t]
    canonical_key = " ".join(lemmas).strip()
    if not canonical_key:
        canonical_key = raw.lower()

    return ParsedItem(
        canonical_key=canonical_key,
        clean_display=clean_display or raw,
        quantity=round(max(0.1, qty), 2),
    )


def ignored_label_words(text: str) -> list[str]:
    """Label words (bio, frisch, ...) that normalize_and_extract drops when matching ``text``."""
    words = [w.strip(".,;:-_/()[]") for w in re.split(r"[\s\-]+", text or "")]
    words = [w for w in words if w]
    removed = [w for w in words if w.lower() in _LABEL_STOPWORDS]
    # An all-label name keeps its words (same rule as in normalize_and_extract).
    return removed if len(removed) < len(words) else []


def resolve_canonical_key(canonical_key: str, aliases: dict[str, str] | None = None) -> str:
    """Resolve user-merged aliases transitively with cycle protection."""
    if not aliases or canonical_key not in aliases:
        return canonical_key
    seen: set[str] = {canonical_key}
    curr = canonical_key
    while curr in aliases:
        nxt = aliases[curr]
        if not nxt or nxt in seen:
            break
        seen.add(nxt)
        curr = nxt
    return curr


def find_matching_open_item(
    target_canonical_key: str,
    open_items: list[dict[str, str | None]],
    aliases: dict[str, str] | None = None,
) -> str | None:
    """
    Check if an item with the same resolved canonical key is already open on the todo list.

    Uses the exact same normalize_and_extract + alias resolution pipeline as purchase learning.
    Returns the matching open item's summary string, or None.
    """
    if not target_canonical_key or not open_items:
        return None
    resolved_target = resolve_canonical_key(target_canonical_key, aliases)
    for item in open_items:
        summary = (item.get("summary") or "").strip()
        if not summary:
            continue
        parsed = normalize_and_extract(summary, item.get("description"))
        if resolve_canonical_key(parsed.canonical_key, aliases) == resolved_target:
            return summary
    return None
