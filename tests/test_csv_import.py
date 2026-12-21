"""Tests for the CSV import: pure parsing helpers, analysis, coordinator and WebSocket API."""

from __future__ import annotations

import json
import time
from collections import Counter
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockUser

from custom_components.shopping_radar.const import CONF_TODO_ENTITY_ID, DOMAIN
from custom_components.shopping_radar.csv_import import (
    CsvContext,
    CsvImportError,
    analyze,
    build_request,
    detect_date_format,
    parse_date,
    parse_quantity,
)
from custom_components.shopping_radar.matching import normalize_and_extract
from custom_components.shopping_radar.store import MAX_IMPORT_PURCHASES, validate_import_payload

BERLIN = ZoneInfo("Europe/Berlin")
TODAY = date(2026, 12, 20)


def to_local(dt: datetime) -> date:
    return dt.astimezone(BERLIN).date()


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------


def make_payload(
    rows: list[tuple[str, ...]], *, entry_id: str = "", **extra: Any
) -> dict[str, Any]:
    """Compact payload like the browser sends: lookup tables + integer index rows.

    Each row is (date, name[, qty[, filter]]); qty "" means empty cell; a 3-tuple has no filter.
    """
    tables: dict[str, list[str]] = {"dates": [], "names": [], "qtys": [], "filters": []}
    lookup: dict[str, dict[str, int]] = {k: {} for k in tables}

    def idx(table: str, value: str | None) -> int:
        if value is None:
            return -1
        if value not in lookup[table]:
            lookup[table][value] = len(tables[table])
            tables[table].append(value)
        return lookup[table][value]

    out_rows = []
    for r in rows:
        padded = list(r) + [None] * (4 - len(r))
        out_rows.append(
            [
                idx("dates", padded[0]),
                idx("names", padded[1]),
                idx("qtys", padded[2]),
                idx("filters", padded[3]),
            ]
        )
    payload = {**tables, "rows": out_rows, **extra}
    if entry_id:
        payload["entry_id"] = entry_id
    return payload


def ctx(purchases: list[dict[str, Any]] | None = None, aliases: dict[str, str] | None = None):
    return CsvContext(purchases or [], aliases or {}, TODAY, to_local)


def run(rows: list[tuple[str, ...]], context: CsvContext | None = None, **extra: Any):
    return analyze(build_request(make_payload(rows, **extra)), context or ctx())


def existing(summary: str, datum: str, qty: float = 1.0) -> dict[str, Any]:
    return {
        "id": f"e-{summary}-{datum}",
        "datum": datum,
        "raw_summary": summary,
        "raw_description": None,
        "quantity": qty,
        "status": "active",
    }


# --------------------------------------------------------------------------------------
# Dates
# --------------------------------------------------------------------------------------


def test_german_dates_are_detected() -> None:
    values = Counter({"03.12.2025": 2, "24.12.2025": 1, "5.1.26": 1})
    det = detect_date_format(values, to_local)
    assert det.format == "dmy_dot" and det.ambiguous is False
    assert parse_date("5.1.26", "dmy_dot", to_local) == date(2026, 1, 5)  # two-digit year


def test_iso_with_time_and_timezone_moves_to_local_day() -> None:
    """23:30 UTC in winter is 00:30 Berlin of the NEXT day; without a zone the date part counts."""
    assert parse_date("2025-12-10T23:30:00Z", "iso", to_local) == date(2025, 12, 11)
    assert parse_date("2025-12-10T23:30:00+00:00", "iso", to_local) == date(2025, 12, 11)
    assert parse_date("2025-12-10T23:30:00-05:00", "iso", to_local) == date(2025, 12, 11)
    assert parse_date("2025-12-10 23:30:00", "iso", to_local) == date(2025, 12, 10)
    assert parse_date("2025-12-10T00:10:00+05:00", "iso", to_local) == date(2025, 12, 9)
    assert parse_date("2025-12-10", "iso", to_local) == date(2025, 12, 10)
    assert parse_date("2025-02-30", "iso", to_local) is None
    assert detect_date_format(Counter({"2025-12-10T23:30:00Z": 3}), to_local).format == "iso"


def test_us_dates_detected_when_day_exceeds_twelve() -> None:
    det = detect_date_format(Counter({"12/31/2025": 1, "01/02/2025": 1, "03/15/2025": 1}), to_local)
    assert det.format == "mdy_slash" and det.ambiguous is False
    assert parse_date("03/15/2025", "mdy_slash", to_local) == date(2025, 3, 15)


def test_ambiguous_slash_dates_default_to_day_first_and_flag() -> None:
    det = detect_date_format(Counter({"01/02/2025": 1, "03/04/2025": 1}), to_local)
    assert det.format == "dmy_slash" and det.ambiguous is True
    assert parse_date("01/02/2025", "dmy_slash", to_local) == date(2025, 2, 1)


def test_other_date_layouts_and_excel_serials() -> None:
    assert parse_date("2025/12/03", "ymd_slash", to_local) == date(2025, 12, 3)
    assert parse_date("03-12-2025", "dmy_dash", to_local) == date(2025, 12, 3)
    assert parse_date("03.12.2025 14:22", "dmy_dot", to_local) == date(2025, 12, 3)
    serial = Counter({"45000": 3, "45123": 2, "45200.5": 1})
    det = detect_date_format(serial, to_local)
    assert det.format == "excel"
    assert parse_date("45000", "excel", to_local) == date(2023, 3, 15)
    # a column that is only partly numeric is NOT treated as Excel serials
    mixed = Counter({"45000": 1, "03.12.2025": 5})
    assert detect_date_format(mixed, to_local).format == "dmy_dot"
    assert parse_date("123", "excel", to_local) is None
    assert detect_date_format(Counter({"hello": 2}), to_local).format is None


def test_future_dates_and_from_date_are_skipped() -> None:
    res = run(
        [("01.01.2099", "Milch"), ("01.06.2024", "Milch"), ("01.06.2025", "Milch")],
        date_from="2025-01-01",
    )
    assert res.skipped["future"] == 1
    assert res.skipped["before_from"] == 1
    assert res.purchases == 1


def test_bad_and_empty_dates_are_reported() -> None:
    res = run([("03.12.2025", "Milch"), ("gestern", "Milch"), ("", "Milch")])
    assert res.skipped["bad_date"] == 1 and res.skipped["empty_date"] == 1
    assert res.purchases == 1


def test_explicit_date_format_overrides_detection() -> None:
    rows = [("01/02/2025", "Milch")]
    assert run(rows).imported_groups[0].day == date(2025, 2, 1)
    assert run(rows, date_format="mdy_slash").imported_groups[0].day == date(2025, 1, 2)


# --------------------------------------------------------------------------------------
# Quantity
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "status", "value"),
    [
        ("", "empty", None),
        ("3", "ok", 3.0),
        ("1,5", "ok", 1.5),
        ("1.5", "ok", 1.5),
        ("2x", "ok", 2.0),
        ("x2", "ok", 2.0),
        ("2 Stk", "ok", 2.0),
        ("2 St.", "ok", 2.0),
        ("3 Stück", "ok", 3.0),
        ("4 pcs", "ok", 4.0),
        ("500 g", "unit", 1.0),
        ("1,5 kg", "unit", 1.0),
        ("0,5l", "unit", 1.0),
        ("250 ml", "unit", 1.0),
        ("0", "nonpositive", None),
        ("-1", "nonpositive", None),
        ("-1,5", "nonpositive", None),
        ("1000", "too_large", None),
        ("0,05", "ok", 0.1),
        ("einige", "text", 1.0),
        ("1.2.3", "text", 1.0),
    ],
)
def test_parse_quantity(text: str, status: str, value: float | None) -> None:
    res = parse_quantity(text)
    assert res.status == status
    assert res.value == value


def test_quantity_rules_in_analysis() -> None:
    rows = [
        ("01.03.2025", "Milch", ""),  # empty -> 1
        ("02.03.2025", "Mehl", "500 g"),  # unit -> 1 + hint
        ("03.03.2025", "Reis", "viel"),  # text -> 1 + hint
        ("04.03.2025", "Storno", "-1"),  # skipped
        ("05.03.2025", "Wasser", "0"),  # skipped
        ("06.03.2025", "Cola", "1000"),  # skipped
        ("07.03.2025", "Eier", "1,5"),
    ]
    res = run(rows)
    qty = {g.key: g.qty for g in res.imported_groups}
    assert qty["milch"] == 1.0 and qty["mehl"] == 1.0 and qty["reis"] == 1.0
    assert qty["ei"] == 1.5
    assert res.skipped["qty_nonpositive"] == 2 and res.skipped["qty_too_large"] == 1
    assert res.hints["unit"] == 1 and res.hints["qty_unreadable"] == 1


def test_quantity_from_name_when_cell_empty_but_column_wins_when_filled() -> None:
    no_column = run([("01.03.2025", "2x Milch")])
    assert no_column.imported_groups[0].qty == 2.0
    empty_cell = run([("01.03.2025", "2x Milch", "")])
    assert empty_cell.imported_groups[0].qty == 2.0
    filled = run([("01.03.2025", "2x Milch", "5")])
    assert filled.imported_groups[0].qty == 5.0
    # the stored name stays the original (the forecast re-parses it the same way)
    assert filled.imported_groups[0].raw_name == "2x Milch"


# --------------------------------------------------------------------------------------
# Articles, duplicates, filter column
# --------------------------------------------------------------------------------------


def test_same_day_rows_in_file_are_summed_into_one_purchase() -> None:
    res = run([("01.03.2025", "Milch", "1"), ("01.03.2025", "milch", "2"), ("02.03.2025", "Milch")])
    assert res.purchases == 2
    first = res.imported_groups[0]
    assert first.day == date(2025, 3, 1) and first.qty == 3.0
    assert res.merged_rows == 1


def test_duplicates_against_existing_purchases_also_via_alias() -> None:
    context = ctx(
        [existing("Hafermilch", "2025-03-01"), existing("Brot", "2025-03-02")],
        aliases={"hafermilch": "milch"},
    )
    res = run(
        [
            ("01.03.2025", "Milch"),  # same product (alias) same day -> duplicate
            ("02.03.2025", "Milch"),  # other day -> new
            ("02.03.2025", "Brote"),  # plural of existing key, same day -> duplicate
        ],
        context,
    )
    assert res.duplicates == 2
    assert res.purchases == 1 and res.imported_groups[0].key == "milch"


def test_second_import_of_same_rows_yields_nothing_new() -> None:
    rows = [("01.03.2025", "Milch", "2"), ("08.03.2025", "Milch"), ("01.03.2025", "Eier")]
    first = run(rows)
    assert first.purchases == 3
    stored = [existing(g.raw_name, g.day.isoformat(), g.qty) for g in first.imported_groups]
    second = run(rows, ctx(stored))
    assert second.purchases == 0 and second.duplicates == 3


def test_article_selection_excludes_and_lists_suggestions() -> None:
    rows = [
        ("01.03.2025", "Milch"),
        ("01.03.2025", "Pfand"),
        ("01.03.2025", "Tragetasche"),
        ("02.03.2025", "Milch"),
    ]
    res = run(rows, excluded=["pfand"])
    assert res.purchases == 3 and res.skipped["excluded"] == 1
    from custom_components.shopping_radar.csv_import import SUGGESTED_EXCLUDE_KEYS

    tasche = normalize_and_extract("Tragetasche").canonical_key
    assert {"pfand", tasche} <= SUGGESTED_EXCLUDE_KEYS
    assert "milch" not in SUGGESTED_EXCLUDE_KEYS
    # excluded articles stay in the article list so the user can re-tick them
    assert {"milch", "pfand", tasche} <= set(res.articles)


def test_filter_column_selection_and_empty_value() -> None:
    rows = [
        ("01.03.2025", "Milch", "", "Rewe"),
        ("01.03.2025", "Zahnpasta", "", "dm"),
        ("02.03.2025", "Brot", "", ""),
        ("03.03.2025", "Seife", "", "dm"),
    ]
    only_dm = run(rows, filter_selected=["dm"])
    assert {g.key for g in only_dm.imported_groups} == {"zahnpasta", "seif"}
    assert only_dm.skipped["filter"] == 2
    with_empty = run(rows, filter_selected=["Rewe", ""])
    assert {g.key for g in with_empty.imported_groups} == {"milch", "brot"}
    assert dict(with_empty.filter_counts) == {"Rewe": 1, "dm": 2, "": 1}
    no_filter = run(rows)
    assert no_filter.purchases == 4 and no_filter.skipped["filter"] == 0


def test_build_request_rejects_malformed_payloads() -> None:
    good = make_payload([("01.03.2025", "Milch")])
    bad_index = {**good, "rows": [[0, 5, -1, -1]]}
    with pytest.raises(CsvImportError):
        build_request(bad_index)
    with pytest.raises(CsvImportError):
        build_request({**good, "rows": [[0, 0, -1]]})
    with pytest.raises(CsvImportError):
        build_request({**good, "names": [1]})
    with pytest.raises(CsvImportError):
        build_request({**good, "date_format": "klingon"})
    with pytest.raises(CsvImportError):
        build_request({**good, "date_from": "gestern"})
    big = {"dates": [], "names": [], "rows": [[-1, -1, -1, -1]] * 50_001}
    with pytest.raises(CsvImportError) as err:
        build_request(big)
    assert err.value.code == "too_many_rows"


def test_backup_validation_keeps_csv_source_and_import_records() -> None:
    payload = {
        "purchases": [
            {
                "datum": "2025-03-01",
                "raw_summary": "Milch",
                "quantity": 2,
                "batch_id": "abc123",
                "source": "csv",
            },
            {"datum": "2025-03-02", "raw_summary": "Brot", "source": "weird"},
        ],
        "csv_imports": [
            {"id": "abc123", "filename": "x.csv", "count": 1, "date_from": "2025-03-01"}
        ],
    }
    clean = validate_import_payload(payload)
    assert clean["purchases"][0]["source"] == "csv"
    assert clean["purchases"][0]["batch_id"] == "abc123"
    assert clean["purchases"][1]["source"] == "auto"
    assert clean["csv_imports"][0]["id"] == "abc123"
    assert clean["csv_imports"][0]["date_to"] is None
    with pytest.raises(ValueError):
        validate_import_payload({"purchases": [], "csv_imports": "nope"})


# --------------------------------------------------------------------------------------
# Coordinator / WebSocket
# --------------------------------------------------------------------------------------


async def _setup_entry(hass: HomeAssistant, entity_id: str):
    init = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    res = await hass.config_entries.flow.async_configure(
        init["flow_id"], {CONF_TODO_ENTITY_ID: entity_id}
    )
    await hass.async_block_till_done()
    return res["result"]


async def _call(client: Any, msg_id: int, msg: dict[str, Any]) -> dict[str, Any]:
    await client.send_json({"id": msg_id, **msg})
    for _ in range(20):
        frame = await client.receive_json()
        if frame.get("id") == msg_id and frame.get("type") == "result":
            return frame
    raise AssertionError("no result frame")


@pytest.fixture
async def setup(hass: HomeAssistant, hass_ws_client, register_todo_entity):
    await hass.config.async_set_time_zone("Europe/Berlin")
    await register_todo_entity("shopping_list", "Einkaufsliste")
    entry = await _setup_entry(hass, "todo.shopping_list")
    client = await hass_ws_client(hass)
    return entry, client


def _csv(entry: Any, rows: list[tuple[str, ...]], **extra: Any) -> dict[str, Any]:
    return make_payload(rows, entry_id=entry.entry_id, filename="einkauf.csv", **extra)


async def test_preview_then_import_then_undo_removes_only_that_import(setup) -> None:
    entry, client = setup
    store = entry.runtime_data.store
    coord = entry.runtime_data.coordinator

    # a real purchase that must survive the whole story
    await coord.async_record_manual_purchase("Butter", date(2025, 1, 5))

    rows = [
        ("01.03.2025", "Milch", "2"),
        ("08.03.2025", "Milch", ""),
        ("15.03.2025", "Milch", ""),
        ("01.03.2025", "Pfand", ""),
        ("xx", "Milch", ""),
    ]
    pre = await _call(client, 1, {"type": "shopping_radar/csv_preview", **_csv(entry, rows)})
    assert pre["success"] is True, pre
    assert pre["result"]["totals"]["purchases"] == 4
    assert pre["result"]["totals"]["skipped"] == {"bad_date": 1}
    assert pre["result"]["date"]["format"] == "dmy_dot"
    assert pre["result"]["target"]["entry_id"] == entry.entry_id
    assert len(store.data["purchases"]) == 1  # preview changes nothing

    res = await _call(
        client,
        2,
        {
            "type": "shopping_radar/csv_import",
            **_csv(entry, rows, excluded=["pfand"]),
            "mapping": {"key": "datum|artikel", "date": "Datum", "article": "Artikel"},
        },
    )
    assert res["success"] is True, res
    result = res["result"]
    assert result["imported"] == 3 and result["new_articles"] == 1
    assert result["new_keys"] == ["milch"]
    assert result["skipped"] == {"bad_date": 1, "excluded": 1}
    assert result["outcome"]  # touched article ended up in some status
    import_id = result["import_id"]

    purchases = store.data["purchases"]
    csv_rows = [p for p in purchases if p["source"] == "csv"]
    assert len(csv_rows) == 3 and all(p["batch_id"] == import_id for p in csv_rows)
    assert all(p["quantity"] > 0 and p["raw_description"] is None for p in csv_rows)
    assert store.data["csv_imports"][0]["id"] == import_id
    assert store.data["csv_imports"][0]["count"] == 3
    assert "datum|artikel" in store.data["csv_mappings"]

    # same file again: nothing new, no new import record
    again = await _call(
        client,
        3,
        {"type": "shopping_radar/csv_import", **_csv(entry, rows, excluded=["pfand"])},
    )
    assert again["result"]["imported"] == 0
    assert again["result"]["duplicates"] == 3
    assert len(store.data["csv_imports"]) == 1

    undo = await _call(
        client,
        4,
        {"type": "shopping_radar/csv_undo", "entry_id": entry.entry_id, "import_id": import_id},
    )
    assert undo["result"]["removed_count"] == 3
    left = store.data["purchases"]
    assert [p["raw_summary"] for p in left] == ["Butter"]
    assert store.data["csv_imports"] == []

    gone = await _call(
        client,
        5,
        {"type": "shopping_radar/csv_undo", "entry_id": entry.entry_id, "import_id": import_id},
    )
    assert gone["success"] is False and gone["error"]["code"] == "unknown_import"


async def test_csv_import_is_admin_only(hass: HomeAssistant, hass_ws_client, setup) -> None:
    entry, _ = setup
    user = MockUser(is_owner=False, groups=[]).add_to_hass(hass)
    token = hass.auth.async_create_access_token(
        await hass.auth.async_create_refresh_token(user, client_id="http://example.com/")
    )
    client = await hass_ws_client(hass, access_token=token)
    rows = [("01.03.2025", "Milch")]
    for i, kind in enumerate(("csv_preview", "csv_import"), start=1):
        res = await _call(client, i, {"type": f"shopping_radar/{kind}", **_csv(entry, rows)})
        assert res["success"] is False and res["error"]["code"] == "unauthorized"
    res = await _call(
        client,
        3,
        {"type": "shopping_radar/csv_undo", "entry_id": entry.entry_id, "import_id": "x"},
    )
    assert res["success"] is False and res["error"]["code"] == "unauthorized"
    assert entry.runtime_data.store.data["purchases"] == []


async def test_limit_of_total_purchases_is_enforced(setup) -> None:
    entry, client = setup
    store = entry.runtime_data.store
    store.data["purchases"] = [
        {
            "id": str(i),
            "datum": "2020-01-01",
            "raw_summary": f"Artikel{i}",
            "quantity": 1.0,
            "status": "active",
        }
        for i in range(MAX_IMPORT_PURCHASES - 1)
    ]
    rows = [("01.03.2025", "Milch"), ("02.03.2025", "Milch")]
    pre = await _call(client, 1, {"type": "shopping_radar/csv_preview", **_csv(entry, rows)})
    assert pre["result"]["limit"]["exceeds"] is True
    res = await _call(client, 2, {"type": "shopping_radar/csv_import", **_csv(entry, rows)})
    assert res["success"] is False and res["error"]["code"] == "too_many_purchases"
    assert len(store.data["purchases"]) == MAX_IMPORT_PURCHASES - 1
    one = await _call(client, 3, {"type": "shopping_radar/csv_import", **_csv(entry, rows[:1])})
    assert one["success"] is True and len(store.data["purchases"]) == MAX_IMPORT_PURCHASES


async def test_json_backup_roundtrip_keeps_csv_source_batch_and_import_records(setup) -> None:
    entry, client = setup
    store = entry.runtime_data.store
    rows = [("01.03.2025", "Milch"), ("08.03.2025", "Milch")]
    res = await _call(client, 1, {"type": "shopping_radar/csv_import", **_csv(entry, rows)})
    import_id = res["result"]["import_id"]

    exp = await _call(client, 2, {"type": "shopping_radar/export_data", "entry_id": entry.entry_id})
    backup = exp["result"]
    assert backup["csv_imports"][0]["id"] == import_id
    assert {p["source"] for p in backup["purchases"]} == {"csv"}

    store.data["purchases"] = []
    store.data["csv_imports"] = []
    imp = await _call(
        client,
        3,
        {"type": "shopping_radar/import_data", "entry_id": entry.entry_id, "payload": backup},
    )
    assert imp["success"] is True
    assert {p["source"] for p in store.data["purchases"]} == {"csv"}
    assert {p["batch_id"] for p in store.data["purchases"]} == {import_id}
    assert store.data["csv_imports"][0]["id"] == import_id

    undo = await _call(
        client,
        4,
        {"type": "shopping_radar/csv_undo", "entry_id": entry.entry_id, "import_id": import_id},
    )
    assert undo["result"]["removed_count"] == 2

    # a backup without the matching purchases drops stale import records
    stale = {**backup, "purchases": []}
    await _call(
        client,
        5,
        {"type": "shopping_radar/import_data", "entry_id": entry.entry_id, "payload": stale},
    )
    assert store.data["csv_imports"] == []


async def test_history_is_not_flooded_by_csv_imports(setup) -> None:
    entry, client = setup
    coord = entry.runtime_data.coordinator
    await coord.async_record_manual_purchase("Echtes Brot", date(2025, 2, 1))
    rows = [(f"{(i % 28) + 1:02d}.{(i // 28) % 12 + 1:02d}.2024", f"Ding{i}") for i in range(300)]
    await _call(client, 1, {"type": "shopping_radar/csv_import", **_csv(entry, rows)})
    await coord.async_record_manual_purchase("Echte Butter", date(2025, 2, 2))

    state = await _call(client, 2, {"type": "shopping_radar/get_state", "entry_id": entry.entry_id})
    purchases = state["result"]["purchases"]
    assert [p["raw_summary"] for p in purchases] == ["Echte Butter", "Echtes Brot"]
    imports = state["result"]["csv_imports"]
    assert len(imports) == 1 and imports[0]["count"] == 300
    assert imports[0]["filename"] == "einkauf.csv"
    assert "csv_mappings" in state["result"]


async def test_same_file_into_two_lists_with_different_filter_values(
    hass: HomeAssistant, hass_ws_client, register_todo_entity
) -> None:
    await hass.config.async_set_time_zone("Europe/Berlin")
    await register_todo_entity("supermarkt", "Supermarkt")
    await register_todo_entity("drogerie", "Drogerie")
    super_entry = await _setup_entry(hass, "todo.supermarkt")
    drug_entry = await _setup_entry(hass, "todo.drogerie")
    client = await hass_ws_client(hass)
    rows = [
        ("01.03.2025", "Milch", "", "Rewe"),
        ("01.03.2025", "Zahnpasta", "", "dm"),
        ("08.03.2025", "Milch", "", "Rewe"),
        ("08.03.2025", "Duschgel", "", "dm"),
    ]
    a = await _call(
        client,
        1,
        {
            "type": "shopping_radar/csv_import",
            **_csv(super_entry, rows, filter_selected=["Rewe"]),
        },
    )
    b = await _call(
        client,
        2,
        {"type": "shopping_radar/csv_import", **_csv(drug_entry, rows, filter_selected=["dm"])},
    )
    assert a["result"]["imported"] == 2 and a["result"]["skipped"] == {"filter": 2}
    assert b["result"]["imported"] == 2
    keys = lambda e: {p["raw_summary"] for p in e.runtime_data.store.data["purchases"]}  # noqa: E731
    assert keys(super_entry) == {"Milch"}
    assert keys(drug_entry) == {"Zahnpasta", "Duschgel"}
    # duplicate protection works per list
    again = await _call(
        client,
        3,
        {
            "type": "shopping_radar/csv_import",
            **_csv(super_entry, rows, filter_selected=["Rewe"]),
        },
    )
    assert again["result"]["imported"] == 0


async def test_auto_push_warning_in_preview(setup) -> None:
    entry, client = setup
    # weekly milk for 6 weeks, last purchase 20 days ago -> overdue
    from datetime import timedelta

    from homeassistant.util import dt as dt_util

    last = dt_util.now().date() - timedelta(days=20)
    rows = [((last - timedelta(days=7 * i)).strftime("%d.%m.%Y"), "Milch") for i in range(6)]

    off = await _call(client, 1, {"type": "shopping_radar/csv_preview", **_csv(entry, rows)})
    assert off["result"]["auto_push"] == {"enabled": False, "would_push": 0, "newly": 0}

    await _call(
        client,
        2,
        {
            "type": "shopping_radar/update_options",
            "entry_id": entry.entry_id,
            "auto_push_enabled": True,
            "auto_push_scope": "overdue",
        },
    )
    on = await _call(client, 3, {"type": "shopping_radar/csv_preview", **_csv(entry, rows)})
    assert on["result"]["auto_push"]["enabled"] is True
    assert on["result"]["auto_push"]["newly"] == 1


async def test_long_gap_option_roundtrip_and_old_import_pause(setup) -> None:
    entry, client = setup
    opts = await _call(
        client, 1, {"type": "shopping_radar/update_options", "entry_id": entry.entry_id}
    )
    assert opts["result"]["options"]["ignore_long_gaps"] is True
    off = await _call(
        client,
        2,
        {
            "type": "shopping_radar/update_options",
            "entry_id": entry.entry_id,
            "ignore_long_gaps": False,
        },
    )
    assert off["result"]["options"]["ignore_long_gaps"] is False
    await _call(
        client,
        3,
        {
            "type": "shopping_radar/update_options",
            "entry_id": entry.entry_id,
            "ignore_long_gaps": True,
        },
    )
    rows = [("01.01.2023", "Milch"), ("08.01.2023", "Milch"), ("01.07.2025", "Milch")]
    await _call(client, 4, {"type": "shopping_radar/csv_import", **_csv(entry, rows)})
    state = await _call(client, 5, {"type": "shopping_radar/get_state", "entry_id": entry.entry_id})
    milk = next(f for f in state["result"]["forecasts"] if f["item_key"] == "milch")
    assert milk["cycle_median"] == 7.0 and milk["ignored_gaps"] == 1


async def test_twenty_thousand_rows_fit_through_the_websocket(setup) -> None:
    """Real HA websocket handler: 20 000 rows (2 500 distinct names) are accepted and fast."""
    entry, client = setup
    rows = []
    for i in range(20_000):
        day = date.fromordinal(date(2022, 1, 1).toordinal() + i % 1000)
        rows.append((day.strftime("%d.%m.%Y"), f"Beispielartikel Nummer {i % 2500}", "1"))
    payload = {"type": "shopping_radar/csv_preview", **_csv(entry, rows)}
    size = len(json.dumps(payload))
    assert size < 4 * 1024 * 1024
    t0 = time.perf_counter()
    pre = await _call(client, 1, payload)
    assert pre["success"] is True, pre
    assert pre["result"]["totals"]["rows"] == 20_000
    t_prev = time.perf_counter() - t0
    t0 = time.perf_counter()
    imp = await _call(client, 2, {**payload, "type": "shopping_radar/csv_import"})
    assert imp["success"] is True and imp["result"]["imported"] > 0
    t_imp = time.perf_counter() - t0
    print(f"\n20k rows: payload {size} bytes, preview {t_prev:.2f}s, import {t_imp:.2f}s")
    assert t_prev < 20 and t_imp < 30


async def test_household_user_cannot_undo_csv_import_via_undo_batch(
    hass: HomeAssistant, hass_ws_client, setup
) -> None:
    entry, admin = setup
    res = await _call(
        admin,
        1,
        {"type": "shopping_radar/csv_import", **_csv(entry, [("01.03.2025", "Milch")])},
    )
    import_id = res["result"]["import_id"]

    user = MockUser(is_owner=False, groups=[]).add_to_hass(hass)
    token = hass.auth.async_create_access_token(
        await hass.auth.async_create_refresh_token(user, client_id="http://example.com/")
    )
    client = await hass_ws_client(hass, access_token=token)
    out = await _call(
        client,
        2,
        {"type": "shopping_radar/undo_batch", "entry_id": entry.entry_id, "batch_id": import_id},
    )
    assert out["success"] is False and out["error"]["code"] == "csv_import_batch"
    assert len(entry.runtime_data.store.data["purchases"]) == 1
    assert len(entry.runtime_data.store.data["csv_imports"]) == 1


# --------------------------------------------------------------------------------------
# Visible auto-merging ("Bio Bananen" counts as "Bananen")
# --------------------------------------------------------------------------------------


async def test_manual_purchase_reports_which_product_it_counts_to(setup) -> None:
    entry, client = setup
    first = await _call(
        client,
        1,
        {
            "type": "shopping_radar/record_purchase",
            "entry_id": entry.entry_id,
            "summary": "Bananen",
            "purchase_date": "2025-03-01",
        },
    )
    assert first["result"]["merged"] is False
    assert first["result"]["display_name"] == "Bananen"

    second = await _call(
        client,
        2,
        {
            "type": "shopping_radar/record_purchase",
            "entry_id": entry.entry_id,
            "summary": "Bio Bananen",
            "purchase_date": "2025-03-08",
        },
    )
    res = second["result"]
    assert res["merged"] is True
    assert res["display_name"] == "Bananen"
    assert res["entered_name"] == "Bio Bananen"
    assert res["item_key"] == first["result"]["item_key"]

    state = await _call(client, 3, {"type": "shopping_radar/get_state", "entry_id": entry.entry_id})
    forecast = next(f for f in state["result"]["forecasts"] if f["item_key"] == res["item_key"])
    assert set(forecast["raw_variants"]) == {"Bananen", "Bio Bananen"}
    assert forecast["variant_notes"] == {"Bio Bananen": ["Bio"]}
    assert forecast["merged_aliases"] == []  # not a user merge, no alias exists
    history = {p["raw_summary"]: p for p in state["result"]["purchases"]}
    assert history["Bio Bananen"]["entered_name"] == "Bio Bananen"
    assert history["Bio Bananen"]["display_name"] == "Bananen"


async def test_ai_result_lists_checked_and_automatically_merged_products(
    hass: HomeAssistant, setup
) -> None:
    from homeassistant.core import ServiceCall, SupportsResponse

    entry, client = setup

    async def _no_suggestions(call: ServiceCall) -> dict[str, Any]:
        return {"conversation_id": "c", "data": "[]"}

    hass.services.async_register(
        "ai_task", "generate_data", _no_suggestions, supports_response=SupportsResponse.ONLY
    )
    hass.states.async_set("ai_task.lokal", "idle", {"friendly_name": "Lokal"})
    for i, name in enumerate(("Bananen", "Bio Bananen", "Milch"), start=1):
        await _call(
            client,
            i,
            {
                "type": "shopping_radar/record_purchase",
                "entry_id": entry.entry_id,
                "summary": name,
                "purchase_date": "2025-03-01",
            },
        )
    res = await _call(
        client,
        10,
        {
            "type": "shopping_radar/ai_suggest_merges",
            "entry_id": entry.entry_id,
            "ai_entity_id": "ai_task.lokal",
        },
    )
    assert res["success"] is True, res
    await hass.async_block_till_done(wait_background_tasks=True)
    st = await _call(
        client, 11, {"type": "shopping_radar/get_state", "entry_id": entry.entry_id}
    )
    job = st["result"]["ai_job"]
    assert job["state"] == "done"
    assert job["result"]["suggestions"] == []
    assert job["checked"] == 2
    merged = job["auto_merged"]
    assert len(merged) == 1 and merged[0]["display_name"] == "Bananen"
    assert set(merged[0]["variants"]) == {"Bananen", "Bio Bananen"}
    assert merged[0]["ignored_words"] == ["Bio"]


def test_csv_article_list_shows_merged_spellings() -> None:
    from custom_components.shopping_radar.csv_import import serialize_preview

    context = ctx()
    res = run(
        [
            ("01.03.2025", "Bananen"),
            ("02.03.2025", "Bio Bananen"),
            ("03.03.2025", "Bananen"),
            ("03.03.2025", "Milch"),
        ],
        context,
    )
    arts = {a["key"]: a for a in serialize_preview(res, context)["articles"]}
    banana = arts[normalize_and_extract("Bananen").canonical_key]
    assert banana["count"] == 3 and banana["name"] == "Bananen"
    assert banana["variants"] == ["Bananen", "Bio Bananen"]
    assert banana["variant_words"] == ["Bio"]
    assert arts["milch"]["variants"] == ["Milch"] and arts["milch"]["variant_words"] == []
