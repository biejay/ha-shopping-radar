"""Tests for grouping products by similar names (receipt abbreviations, typos, compounds)."""

from __future__ import annotations

import pytest

from custom_components.shopping_radar.name_groups import (
    GROUP_SIMILARITY,
    different_variety,
    name_fits,
    name_similarity,
    name_tokens,
    similar_name_groups,
)


def test_name_tokens_split_receipt_names() -> None:
    assert name_tokens("Hähn.MiniSteaks BBQ") == ["haehn", "mini", "steaks", "bbq"]
    assert name_tokens("Soft ChunkyCook") == ["soft", "chunky", "cook"]
    assert name_tokens("Frosta XXLHähn.Gul.") == ["frosta", "xxl", "haehn", "gul"]
    assert name_tokens("Baby Strampl-0526442") == ["baby", "strampl"]
    assert name_tokens("H-Milch 3,5%") == ["milch"]
    assert name_tokens("Géramont Käse.") == ["geramont", "kaese"]
    assert name_tokens("") == []


def _sim(a: str, b: str) -> float:
    return name_similarity(name_tokens(a), name_tokens(b))


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("Toilettenpap.", "Toilettenpapier XXL"),  # cut off
        ("Soft Chunky Co", "Soft ChunkyCook"),  # cut off and run together
        ("Hähnchen-Brustfilet", "Hähnchenbrustfilet"),  # same letters
        ("Wasser still", "Mineralwasser still"),  # compound
        ("Crossaint Nuss", "Croissant Nuss"),  # typo
        ("Küchentuch m.Dekor", "Küchentücher"),  # umlaut written out
        ("Brot Fladen So.", "Brot Fladenb. S"),
        ("Tort. Ricotta-Spinat", "TortelloniRicott-Sp."),
    ],
)
def test_similar_names_reach_the_threshold(first: str, second: str) -> None:
    assert _sim(first, second) >= GROUP_SIMILARITY


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("Kiwi Gold", "Goldkrüstchen"),
        ("Nutella", "Alpenvollmilchschoko"),
        ("Dt. Markenbutter", "Vegane Butter"),
        ("Banane lose", "Zott S.Jogh.Bananen."),
        ("Gouda Scheiben", "Feine Scheiben Natur"),
    ],
)
def test_different_names_stay_apart(first: str, second: str) -> None:
    assert _sim(first, second) < GROUP_SIMILARITY


def test_groups_hold_similar_products_and_leave_out_the_rest() -> None:
    names = [
        ["Toilettenpap."],
        ["Nutella"],
        ["Toilettenpapier XXL"],
        ["Soft Chunky Co"],
        ["Alpenvollmilchschoko"],
        ["Soft ChunkyCook", "Soft Chunky Cookies"],
    ]
    assert similar_name_groups(names) == [[0, 2], [3, 5]]


def test_spellings_of_a_product_count_as_its_names() -> None:
    # Only the second spelling of product 0 resembles product 1.
    assert similar_name_groups([["Klopapier", "Toilettenpap."], ["Toilettenpapier XXL"]]) == [
        [0, 1]
    ]


def test_groups_never_grow_beyond_the_limit() -> None:
    names = [[f"Croissant {filling}"] for filling in ("Nuss", "Butter", "Pist.", "Brio", "Mohn")]
    names += [["Croissant"], ["Croiss. Nougat"], ["Croissant Schoko"]]
    groups = similar_name_groups(names, max_size=3)
    assert groups
    assert all(2 <= len(group) <= 3 for group in groups)
    flat = [idx for group in groups for idx in group]
    assert len(flat) == len(set(flat))


def test_grouping_is_stable() -> None:
    names = [["Wasser still"], ["Mineralwasser still"], ["Mineralwasser"], ["Wasser medium"]]
    assert similar_name_groups(names) == similar_name_groups(list(names))


def test_nothing_to_group() -> None:
    assert similar_name_groups([]) == []
    assert similar_name_groups([["Nutella"], ["Gurken"], [""]]) == []


@pytest.mark.parametrize(
    ("first", "second", "different"),
    [
        ("Mini Rostbratwurst", "Vegan.Rostbratwürst.", True),
        ("Veg.Brota.Tom.Mozz.", "Brotaufst.Tom.-Mozz.", True),
        ("Joghurt mild 1,5%", "Joghurt mild 3,5%", True),
        ("Griech.Joghurt10%", "Griech.Joghurt 1%", True),
        ("Kokosnuss-Mil Normal", "Kokosnuss-Mil Light", True),
        ("Milch laktosefrei", "Milch", True),
        ("H-Milch 3,5%", "H-Milch 3,5% XXL", False),
        ("H-Milch", "H-Milch 3,5%", False),  # one side without a percentage decides nothing
        ("Milch 3,50%", "Milch 3,5 %", False),
        ("Toilettenpap.", "Toilettenpapier XXL", False),
        ("Reinigungshe-0471212", "Reinigungsbü-0478997", True),  # article numbers
        ("Türstoppefla-0493391", "Türstopperho-0493391", False),
        # same base, a word of its own on each side: another flavour or product
        ("Farmer Cookies White", "Farmer Cookies Hazel", True),
        ("Bacon Scheiben", "Gouda Scheiben", True),
        ("Bull'sEyeFeink.Steak", "Bull'sEyeFein.Garlic", True),
        ("Croissant Nuss", "Croissant Pist.", True),
        ("Tortelloni Tom-Mozz.", "Tort. Ricotta-Spinat", True),
        # abbreviations, packaging words and label words are not a word of their own
        ("Müller Milchr.Kirsch", "Müller Milchr. Kir.", False),
        ("Tort. Ricotta-Spinat", "TortelloniRicott-Sp.", False),
        ("H-Milch 3,5% XXL", "H-Milch 3,5% OGT", False),
        ("Cocktailstr.Tomaten", "Bio Cocktailstr.Toma", False),
        ("Rosenbrötchen hell", "Brötchen Rosen", False),
        # nothing in common: a synonym, the AI decides
        ("Spüli", "Spülmittel", False),
        ("Möhren", "Karotten", False),
    ],
)
def test_different_variety(first: str, second: str, different: bool) -> None:
    assert different_variety([first], [second]) is different


def test_variety_looks_at_all_spellings() -> None:
    assert different_variety(["Aufstrich", "Aufstrich vegan"], ["Aufstrich"])


def test_own_words_count_only_if_every_spelling_differs() -> None:
    # One spelling of the first product matches the second one exactly.
    assert not different_variety(["Cookies White", "Cookies"], ["Cookies Hazel"])


@pytest.mark.parametrize(
    ("candidate", "target", "other", "fits"),
    [
        ("Toilettenpapier", "Toilettenpapier .", "Toilettenpap.", True),
        ("Fladenbrot", "Brot Fladen So.", "Brot Fladenb. S", True),
        ("Goldkrüstchen", "Goldkrüstchen", "Goldkürstchern", True),
        ("Milch", "Müller Milchr.Kirsch", "Müller Milchr. Kir.", False),  # too general
        ("Mineralwasser", "Wasser medium", "Mineralwasser medium", False),  # loses "medium"
        ("Matcha ohne Milch", "No Milk Matcha", "No Milk Matcha Erdb.", False),  # made up
        ("Hohes C Super Shredded", "Hohes C SuperSh.Reg.", "HohesC SuperSh.Antio", False),
        ("", "Spülmittel", "Spüli", False),
    ],
)
def test_name_fits(candidate: str, target: str, other: str, fits: bool) -> None:
    assert name_fits(candidate, [target], [target, other]) is fits
