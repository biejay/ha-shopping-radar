"""Unit tests for unified DE/EN plural normalization, quantity parsing, and duplicate matching."""

from __future__ import annotations

import pytest

from custom_components.shopping_radar.matching import (
    find_matching_open_item,
    normalize_and_extract,
    resolve_canonical_key,
)


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ("Gurke", "Gurken"),
        ("Bio Gurken", "Gurke"),
        ("Zitrone", "Zitronen"),
        ("Tomato", "Tomatoes"),
        ("Potato", "Potatoes"),
        ("Ei", "Eier"),
        ("Bio-Eier 10er", "Ei"),
        ("Apfel", "Äpfel"),
        ("Zwiebel", "Zwiebeln"),
        ("Kartoffel", "Kartoffeln"),
        ("Nudel", "Nudeln"),
        ("Orange", "Orangen"),
        ("Orange", "Oranges"),
        ("Strawberry", "Strawberries"),
        ("Cookie", "Cookies"),
        ("Kaffee", "Kaffees"),
        ("Radieschen", "Bio Radieschen"),
        ("Brötchen", "Frische Brötchen"),
        ("Vegane Butter", "Vegan Butter"),
    ],
)
def test_positive_plural_and_qualifier_equivalence(left: str, right: str) -> None:
    """Pairs representing the same underlying product must yield the same canonical_key."""
    p_left = normalize_and_extract(left)
    p_right = normalize_and_extract(right)
    assert p_left.canonical_key == p_right.canonical_key, (
        f"Expected '{left}' ({p_left.canonical_key}) == '{right}' ({p_right.canonical_key})"
    )


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ("Brot hell", "Brot dunkel"),
        ("Vegane Butter", "Butter"),
        ("Laktosefreie Milch", "Milch"),
        ("Alkoholfreies Bier", "Bier"),
        ("Mozzarella", "Mozzarella Sticks"),
        ("H-Milch 3,5%", "H-Milch 1,5%"),
        ("Paprika rot", "Paprika gelb"),
    ],
)
def test_negative_distinguishing_modifiers_stay_separate(left: str, right: str) -> None:
    """Semantically distinct products must never be collapsed into the same canonical_key."""
    p_left = normalize_and_extract(left)
    p_right = normalize_and_extract(right)
    assert p_left.canonical_key != p_right.canonical_key, (
        f"Expected '{left}' != '{right}', both became '{p_left.canonical_key}'"
    )


@pytest.mark.parametrize(
    ("summary", "description", "expected_base_word", "expected_qty"),
    [
        ("Milch", None, "Milch", 1.0),
        ("2x Milch", None, "Milch", 2.0),
        ("Milch 2x", None, "Milch", 2.0),
        ("x2 Eier", None, "Ei", 2.0),
        ("2 Milch", None, "Milch", 2.0),
        ("Milch (2)", None, "Milch", 2.0),
        ("Milch [qty:3]", None, "Milch", 3.0),
        ("500 g Hack", None, "Hack", 1.0),
        ("2x 500g Hack", None, "Hack", 2.0),
        ("Wasser 6x1,5l", None, "Wasser", 6.0),
        # Bring! style quantity in TodoItem.description
        ("Milch", "2", "Milch", 2.0),
        ("Milch", "3 Packungen", "Milch", 3.0),
        ("Hack", "500g", "Hack", 1.0),
        # Source suffix round-trip ('von Shopping Radar' / 'from Shopping Radar' + legacy)
        ("Vollmilch (von Shopping Radar)", None, "Vollmilch", 1.0),
        ("2x Vollmilch (von Shopping Radar)", None, "Vollmilch", 2.0),
        ("Eier 2x (von Shopping Radar)", None, "Ei", 2.0),
        ("Vollmilch - von Shopping Radar", None, "Vollmilch", 1.0),
        ("Milk (from Shopping Radar)", None, "Milk", 1.0),
        ("Vollmilch (von Einkaufsradar)", None, "Vollmilch", 1.0),
    ],
)
def test_quantity_extraction_and_key_stability(
    summary: str,
    description: str | None,
    expected_base_word: str,
    expected_qty: float,
) -> None:
    """All quantity forms extract the right multiplier while keeping the product key identical."""
    parsed = normalize_and_extract(summary, description)
    base = normalize_and_extract(expected_base_word)
    assert parsed.canonical_key == base.canonical_key
    assert parsed.quantity == pytest.approx(expected_qty)


def test_alias_cycle_safety_and_open_list_duplicate_detection() -> None:
    """Alias chains and cycles resolve safely and duplicate check matches open list variants."""
    aliases = {"karott": "möhr", "gelbe rüb": "karott"}
    assert resolve_canonical_key("gelbe rüb", aliases) == "möhr"

    # Guard against accidental cyclic map
    cyclic = {"a": "b", "b": "a"}
    assert resolve_canonical_key("a", cyclic) in {"a", "b"}

    open_items = [
        {"summary": "2x Bio Gurken", "description": None},
        {"summary": "Milch", "description": "2 Packungen"},
    ]
    gurke_key = normalize_and_extract("Gurke").canonical_key
    zitrone_key = normalize_and_extract("Zitrone").canonical_key
    assert find_matching_open_item(gurke_key, open_items, aliases) == "2x Bio Gurken"
    assert find_matching_open_item(zitrone_key, open_items, aliases) is None
