"""Names from the shopping list and products from receipts: links, questions, own names."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from custom_components.shopping_radar.forecast import (
    ForecastOptions,
    ItemForecast,
    compute_forecasts,
)
from custom_components.shopping_radar.matching import normalize_and_extract, resolve_canonical_key
from custom_components.shopping_radar.name_links import (
    connect_custom_names,
    find_name_questions,
    separate_alias,
    set_custom_name,
    set_name_link,
    tidy_list_name,
    undo_name_link,
)

TODAY = date(2026, 12, 20)
NOW = "2026-12-20T10:00:00+00:00"


def _buy(name: str, *days_ago: int, source: str = "csv") -> list[dict[str, Any]]:
    return [
        {
            "id": f"{name}-{n}-{source}",
            "datum": (TODAY - timedelta(days=n)).isoformat(),
            "raw_summary": name,
            "raw_description": None,
            "quantity": 1.0,
            "source": source,
            "status": "active",
        }
        for n in days_ago
    ]


def _data(*purchases: list[dict[str, Any]], **extra: Any) -> dict[str, Any]:
    return {
        "purchases": [p for block in purchases for p in block],
        "aliases": {},
        "item_settings": {},
        "name_links": {},
        **extra,
    }


def _forecasts(data: dict[str, Any]) -> list[ItemForecast]:
    return compute_forecasts(
        data["purchases"], data["aliases"], data["item_settings"], {}, ForecastOptions(), TODAY
    )


def _key(name: str) -> str:
    return normalize_and_extract(name).canonical_key


def _questions(data: dict[str, Any], *open_names: str) -> list[dict[str, Any]]:
    return find_name_questions(
        forecasts=_forecasts(data),
        open_items=[{"summary": n, "description": None} for n in open_names],
        purchases=data["purchases"],
        aliases=data["aliases"],
        item_settings=data["item_settings"],
        name_links=data["name_links"],
        today=TODAY,
    )


def _candidates(data: dict[str, Any], name: str) -> list[str]:
    question = next(q for q in _questions(data, name) if q["name"] == name)
    return [c["name"] for c in question["candidates"]]


# --------------------------------------------------------------------------------------
# A name given to a product
# --------------------------------------------------------------------------------------


def test_renamed_product_owns_its_name_on_the_list() -> None:
    """Checking off "Milch" must count for the product the user renamed to "Milch"."""
    data = _data(_buy("Frischmilch 3,5%", 30, 20, 10))
    product = _key("Frischmilch 3,5%")

    result = set_custom_name(data, product, "Milch")
    assert result.status == "linked"
    data["purchases"] += _buy("Milch", 0, source="auto")

    forecasts = _forecasts(data)
    assert [f.item_key for f in forecasts] == [product]
    assert forecasts[0].display_name == "Milch"
    assert forecasts[0].purchase_days == 4


def test_renaming_joins_a_product_that_only_came_from_the_list() -> None:
    """The second product caused by the old bug disappears into the renamed one."""
    data = _data(_buy("Frischmilch 3,5%", 30, 20, 10), _buy("Milch", 3, source="auto"))
    result = set_custom_name(data, _key("Frischmilch 3,5%"), "Milch")
    assert result.status == "joined"
    assert len(_forecasts(data)) == 1


def test_renaming_to_the_name_of_an_established_product_asks_instead_of_merging() -> None:
    """Two products with receipt history are never merged silently."""
    data = _data(_buy("Frischmilch 3,5%", 30, 20, 10), _buy("Milch", 25, 15, 5))
    result = set_custom_name(data, _key("Frischmilch 3,5%"), "Milch")
    assert result.status == "taken"
    assert result.other == _key("Milch")
    assert data["aliases"] == {}
    assert len(_forecasts(data)) == 2

    question = _questions(data)[0]
    assert question["kind"] == "same_name"
    assert question["key"] == _key("Frischmilch 3,5%")
    assert [c["item_key"] for c in question["candidates"]] == [_key("Milch")]


def test_ignored_or_renamed_products_are_not_joined_by_a_rename() -> None:
    """Whatever the user set up for a product by hand stays untouched."""
    for setting in ({"ignored": True}, {"custom_display_name": "Kuhmilch"}):
        data = _data(_buy("Frischmilch 3,5%", 30, 20, 10), _buy("Milch", 3, source="auto"))
        data["item_settings"][_key("Milch")] = dict(setting)
        assert set_custom_name(data, _key("Frischmilch 3,5%"), "Milch").status == "taken"
        assert data["aliases"] == {}


def test_second_rename_releases_the_old_name_unless_it_was_used() -> None:
    """A mistyped or wrong name must not keep collecting purchases."""
    product = _key("Frischmilch 3,5%")
    data = _data(_buy("Frischmilch 3,5%", 30, 20, 10))
    set_custom_name(data, product, "Sojadrink")
    assert resolve_canonical_key(_key("Sojadrink"), data["aliases"]) == product
    set_custom_name(data, product, "Milch")
    assert _key("Sojadrink") not in data["aliases"]
    assert resolve_canonical_key(_key("Milch"), data["aliases"]) == product

    # Bought under that name in the meantime: those purchases stay with the product.
    data["purchases"] += _buy("Milch", 1, source="auto")
    set_custom_name(data, product, "Vollmilch")
    assert resolve_canonical_key(_key("Milch"), data["aliases"]) == product
    set_custom_name(data, product, "")
    assert _key("Vollmilch") not in data["aliases"]
    assert data["item_settings"][product]["custom_display_name"] is None


def test_existing_custom_names_are_connected_once_most_bought_first() -> None:
    """Names given before v0.6.0: the most bought product gets the name, the other one asks."""
    data = _data(
        _buy("Spitzpaprika", 40, 30, 20, 10),
        _buy("Paprika Trio", 35, 5),
        _buy("Paprika", 2, source="auto"),
        _buy("Tafelwasser", 9, 6, 3),
    )
    for product, name in (("Paprika Trio", "Paprika"), ("Spitzpaprika", "Paprika")):
        data["item_settings"][_key(product)] = {"custom_display_name": name}
    data["item_settings"][_key("Tafelwasser")] = {"custom_display_name": "Wasser"}

    assert connect_custom_names(data) == 2
    assert resolve_canonical_key(_key("Paprika"), data["aliases"]) == _key("Spitzpaprika")
    assert resolve_canonical_key(_key("Wasser"), data["aliases"]) == _key("Tafelwasser")

    question = _questions(data)[0]
    assert (question["kind"], question["key"]) == ("same_name", _key("Paprika Trio"))
    # "Keep apart" is remembered
    set_name_link(data, _key("Paprika Trio"), "Paprika", [], own=True, now=NOW)
    assert _questions(data) == []


# --------------------------------------------------------------------------------------
# Names on the list without receipt history
# --------------------------------------------------------------------------------------


def test_list_names_find_their_receipt_products() -> None:
    """Compounds, abbreviations, cut-off names, synonyms and typos."""
    data = _data(
        _buy("Hofgut Markenbutter", 40, 30, 20, 10),
        _buy("Butterkekse", 41, 31),
        _buy("Sojadrink", 25, 15, 5),
        _buy("Hafer Crunchy", 26),
        _buy("Bacon gewürfelt", 50, 22),
        _buy("Toilettenpap.", 60, 12),
        _buy("Broccoli", 14, 7),
        _buy("Fleischtomaten", 13, 6, 2),
    )
    assert _candidates(data, "Butter")[0] == "Hofgut Markenbutter"
    assert "Butterkekse" not in _candidates(data, "Butter")
    assert _candidates(data, "Sojamilch") == ["Sojadrink"]
    assert _candidates(data, "Speck") == ["Bacon gewürfelt"]
    assert _candidates(data, "Toilettenpapier") == ["Toilettenpap."]
    assert _candidates(data, "Klopapier") == ["Toilettenpap."]
    assert _candidates(data, "Brokkoli") == ["Broccoli"]
    assert _candidates(data, "Tomaten") == ["Fleischtomaten"]


def test_only_the_first_part_in_common_is_no_candidate() -> None:
    """Sesame oil is not crispbread with sesame, a cake tin is not a cake fork."""
    data = _data(
        _buy("Knäckebrot Sesam", 20, 10),
        _buy("Kuchengabeln", 21, 11),
        _buy("Eis Erdnuss", 22, 12),
        _buy("Brötchen mit Butter", 23, 13),
    )
    assert _candidates(data, "Sesamöl") == []
    assert _candidates(data, "Kuchenform") == []
    assert _candidates(data, "Erdnussmus") == []
    # an ingredient named after "mit" is weaker than the product itself
    data["purchases"] += _buy("Süßrahmbutter", 9, 5)
    assert _candidates(data, "Butter")[0] == "Süßrahmbutter"


def test_other_varieties_are_no_candidates() -> None:
    """Vegan on the list never means the product without that mark; fat levels must fit."""
    data = _data(_buy("Butter mild", 20, 10), _buy("Landmilch 3,8%", 21, 11))
    assert _candidates(data, "Vegane Butter") == []
    assert _candidates(data, "Milch 1,5%") == []
    assert _candidates(data, "Milch") == ["Landmilch 3,8%"]


def test_known_names_are_not_asked_about() -> None:
    """No question for receipt products, linked names, decided names and ignored products."""
    data = _data(_buy("Hofgut Markenbutter", 30, 20, 10), _buy("Eier", 12, 5))
    assert _questions(data, "Eier", "Hofgut Markenbutter") == []
    assert [q["name"] for q in _questions(data, "Butter")] == ["Butter"]
    data["aliases"][_key("Butter")] = _key("Hofgut Markenbutter")
    assert _questions(data, "Butter") == []
    data["aliases"].clear()
    set_name_link(data, _key("Butter"), "Butter", [], own=True, now=NOW)
    assert _questions(data, "Butter") == []


def test_names_without_any_candidate_are_listed_only_with_receipts() -> None:
    """They can be assigned by hand, but only where receipts and list meet."""
    with_receipts = _data(_buy("Eier", 12, 5))
    assert [q["candidates"] for q in _questions(with_receipts, "Knete")] == [[]]
    list_only = _data(_buy("Eier", 12, 5, source="auto"))
    assert _questions(list_only, "Knete") == []


def test_list_without_receipts_only_asks_for_near_certain_doubles() -> None:
    """Users without a CSV import are not asked about every new product."""
    data = _data(
        _buy("Möhren", 28, 21, 14, 7, source="auto"), _buy("Joghurt", 9, 6, 3, source="auto")
    )
    assert _candidates(data, "Karotten") == ["Möhren"]
    assert _questions(data, "Kirschjoghurt") == []
    # bought often enough under its own name: a product of its own
    data["purchases"] += _buy("Karotten", 25, 18, 11, source="auto")
    assert _questions(data, "Karotten") == []


# --------------------------------------------------------------------------------------
# Answers
# --------------------------------------------------------------------------------------


def test_link_join_and_undo_restore_everything() -> None:
    """One tap links, a second product joins, taking it back leaves no trace."""
    data = _data(
        _buy("Hofgut Markenbutter", 40, 30, 20, 10),
        _buy("Landbutter", 35, 5),
        _buy("Butter", 1, source="auto"),
    )
    brand, meadow, butter = _key("Hofgut Markenbutter"), _key("Landbutter"), _key("Butter")

    assert set_name_link(data, butter, "Butter", [brand], now=NOW) == brand
    by_key = {f.item_key: f for f in _forecasts(data)}
    assert set(by_key) == {brand, meadow}
    assert by_key[brand].display_name == "Butter"  # called what the list calls it
    assert by_key[brand].purchase_days == 5
    assert _questions(data, "Butter") == []

    set_name_link(data, butter, "Butter", [brand, meadow], now=NOW)
    assert [f.purchase_days for f in _forecasts(data)] == [7]

    undo_name_link(data, butter)
    assert data["aliases"] == {}
    assert data["name_links"] == {}
    assert {f.display_name for f in _forecasts(data)} == {
        "Hofgut Markenbutter",
        "Landbutter",
        "Butter",
    }
    assert [q["name"] for q in _questions(data, "Butter")] == ["Butter"]


def test_link_keeps_a_name_the_user_has_chosen() -> None:
    data = _data(_buy("Hofgut Markenbutter", 30, 20, 10))
    brand = _key("Hofgut Markenbutter")
    set_custom_name(data, brand, "Gute Butter")
    set_name_link(data, _key("Butter"), "Butter", [brand], now=NOW)
    assert data["item_settings"][brand]["custom_display_name"] == "Gute Butter"
    undo_name_link(data, _key("Butter"))
    assert data["item_settings"][brand]["custom_display_name"] == "Gute Butter"


def test_link_ignores_notes_on_the_list_when_naming_the_product() -> None:
    assert tidy_list_name("Früchtetee (den ohne Zucker 🙂)") == "Früchtetee"
    assert tidy_list_name("Springform?") == "Springform"
    assert tidy_list_name("Mehl oder Stärke oder Grieß") == ""

    data = _data(_buy("Teebeutel Kräuter", 30, 20, 10))
    product = _key("Teebeutel Kräuter")
    note = "Früchtetee (den ohne Zucker)"
    set_name_link(data, _key(note), note, [product], now=NOW)
    assert data["item_settings"][product]["custom_display_name"] == "Früchtetee"
    # Next time without the note: still the same product
    assert resolve_canonical_key(_key("Früchtetee"), data["aliases"]) == product
    undo_name_link(data, _key(note))
    assert data["aliases"] == {}


def test_separating_a_linked_name_does_not_ask_again() -> None:
    """The "separate" button in the product details is an answer, too."""
    data = _data(_buy("Hofgut Markenbutter", 30, 20, 10), _buy("Butter", 1, source="auto"))
    brand, butter = _key("Hofgut Markenbutter"), _key("Butter")
    set_name_link(data, butter, "Butter", [brand], now=NOW)
    assert separate_alias(data, butter, now=NOW) is True
    assert separate_alias(data, butter, now=NOW) is False
    assert {f.display_name for f in _forecasts(data)} == {"Hofgut Markenbutter", "Butter"}
    assert _questions(data, "Butter") == []
