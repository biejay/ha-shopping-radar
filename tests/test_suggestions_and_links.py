"""Suggestions for automations and names from the list, through Home Assistant."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest
from homeassistant import config_entries
from homeassistant.components.todo import TodoItem, TodoItemStatus
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockUser

from custom_components.shopping_radar.const import CONF_TODO_ENTITY_ID, DOMAIN
from custom_components.shopping_radar.store import ShoppingRadarStore, validate_import_payload

LIST = "todo.einkauf"


def _csv(name: str, *days_ago: int) -> list[dict[str, Any]]:
    today = dt_util.now().date()
    return [
        {
            "id": f"{name}-{n}",
            "datum": (today - timedelta(days=n)).isoformat(),
            "recorded_at": "2026-01-01T10:00:00+00:00",
            "raw_summary": name,
            "raw_description": None,
            "quantity": 1.0,
            "ha_uid": None,
            "batch_id": "b1",
            "source": "csv",
            "status": "active",
        }
        for n in days_ago
    ]


async def _setup(hass: HomeAssistant, register_todo_entity, *open_names: str, purchases=()):
    entity = await register_todo_entity(
        "einkauf",
        "Einkauf",
        initial_items=[
            TodoItem(uid=f"u{i}", summary=name, status=TodoItemStatus.NEEDS_ACTION)
            for i, name in enumerate(open_names)
        ],
    )
    init = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    res = await hass.config_entries.flow.async_configure(
        init["flow_id"], {CONF_TODO_ENTITY_ID: LIST}
    )
    await hass.async_block_till_done()
    entry = res["result"]
    entry.runtime_data.store.data["purchases"].extend(purchases)
    entry.runtime_data.store.async_schedule_save()
    await entry.runtime_data.coordinator.async_recompute_only()
    return entry, entity


async def _check_off(hass: HomeAssistant, uid: str) -> None:
    await hass.services.async_call(
        "todo",
        "update_item",
        {"entity_id": LIST, "item": uid, "status": "completed"},
        blocking=True,
    )
    await hass.async_block_till_done()


def _shown(entry, name: str) -> list[Any]:
    return [f for f in entry.runtime_data.coordinator.data.forecasts if f.display_name == name]


class _Client:
    """Small helper around a websocket client: send a command, get its result."""

    def __init__(self, client: Any, entry_id: str) -> None:
        self._client, self._entry_id, self._id = client, entry_id, 0

    async def __call__(self, command: str, **data: Any) -> dict[str, Any]:
        self._id += 1
        await self._client.send_json(
            {
                "id": self._id,
                "type": f"shopping_radar/{command}",
                "entry_id": self._entry_id,
                **data,
            }
        )
        return await self._client.receive_json()

    async def result(self, command: str, **data: Any) -> Any:
        answer = await self(command, **data)
        assert answer["success"], answer
        return answer["result"]


# --------------------------------------------------------------------------------------
# Renamed products
# --------------------------------------------------------------------------------------


async def test_renamed_product_is_seen_on_the_list_and_learns_from_it(
    hass: HomeAssistant, hass_ws_client, register_todo_entity
) -> None:
    """The product called "Milch" by the user is the "Milch" on the list."""
    entry, _ = await _setup(
        hass, register_todo_entity, "Milch", purchases=_csv("Frischmilch 3,5%", 40, 30, 20, 10)
    )
    ws = _Client(await hass_ws_client(hass), entry.entry_id)
    before = entry.runtime_data.coordinator.data
    product = before.forecasts[0].item_key
    assert [f.item_key for f in before.suggestions] == [product]

    res = await ws.result("update_item", item_key=product, custom_display_name="Milch")
    assert res["name_result"] == {"status": "linked", "other": None}
    assert res["setting"]["custom_display_name"] == "Milch"
    snap = entry.runtime_data.coordinator.data
    assert snap.forecasts[0].on_open_list is True
    assert snap.suggestions == []

    added = await ws.result("add_to_list", item_keys=[product])
    assert added == {"added": [], "skipped_existing": ["Milch"]}

    await _check_off(hass, "u0")
    (milk,) = entry.runtime_data.coordinator.data.forecasts
    assert (milk.item_key, milk.purchase_days, milk.days_since_last) == (product, 5, 0)


async def test_name_of_another_product_is_reported_and_can_be_merged(
    hass: HomeAssistant, hass_ws_client, register_todo_entity
) -> None:
    """Same name twice: the panel gets the other product to ask about; the list covers both."""
    entry, entity = await _setup(
        hass,
        register_todo_entity,
        purchases=[*_csv("Frischmilch 3,5%", 40, 30, 20, 10), *_csv("Milch", 25, 15, 5)],
    )
    ws = _Client(await hass_ws_client(hass), entry.entry_id)
    renamed = _shown(entry, "Frischmilch 3,5%")[0].item_key

    res = await ws.result("update_item", item_key=renamed, custom_display_name="Milch")
    assert res["name_result"]["status"] == "taken"
    assert res["name_result"]["other"] == {"item_key": "milch", "name": "Milch", "purchase_days": 3}

    entity.set_items_direct(
        [TodoItem(uid="m", summary="Milch", status=TodoItemStatus.NEEDS_ACTION)]
    )
    await hass.async_block_till_done()
    assert [f.on_open_list for f in _shown(entry, "Milch")] == [True, True]

    (question,) = (await ws.result("get_state"))["name_questions"]
    assert (question["kind"], question["key"]) == ("same_name", renamed)
    await ws.result("set_name_link", name_key=renamed, item_keys=["milch"])
    (merged,) = entry.runtime_data.coordinator.data.forecasts
    assert (merged.item_key, merged.purchase_days) == ("milch", 7)


async def test_names_given_before_the_update_are_connected_once(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    """Stored data of v0.5.x: given names count for the list from the first start on."""
    stored = {
        "purchases": _csv("Frischmilch 3,5%", 40, 30, 20, 10),
        "item_settings": {"frischmilch 3,5%": {"custom_display_name": "Milch"}},
        "aliases": {},
    }
    hass_storage[f"{DOMAIN}.abc"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"{DOMAIN}.abc",
        "data": stored,
    }
    store = ShoppingRadarStore(hass, "abc")
    await store.async_load()
    assert store.data["aliases"] == {"milch": "frischmilch 3,5%"}
    assert hass_storage[f"{DOMAIN}.abc"]["minor_version"] == 2

    # Separated by hand later: the next start must not connect it again.
    store.data["aliases"].clear()
    await store.async_flush()
    again = ShoppingRadarStore(hass, "abc")
    await again.async_load()
    assert again.data["aliases"] == {}


async def test_backup_keeps_answers_and_connects_names_of_old_backups(
    hass: HomeAssistant,
) -> None:
    store = ShoppingRadarStore(hass, "abc")
    store.data.update(
        purchases=_csv("Hofgut Markenbutter", 20, 10),
        aliases={"butter": "hofgut markenbutter", "landbutter": "hofgut markenbutter"},
        item_settings={
            "hofgut markenbutter": {
                "ignored": False,
                "custom_display_name": "Butter",
                "snoozed_until": None,
                "name_key": "butter",
            }
        },
        name_links={
            "butter": {
                "name": "Butter",
                "joined": ["hofgut markenbutter", "landbutter"],
                "given": "Butter",
                "at": "2026-12-20T10:00:00+00:00",
            }
        },
        ai_dismissed=[["a", "b"]],
    )
    backup = store.export_data()
    other = ShoppingRadarStore(hass, "def")
    other.import_data(backup)
    for field in ("purchases", "aliases", "item_settings", "name_links", "ai_dismissed"):
        assert other.data[field] == store.data[field], field

    old = {
        "purchases": _csv("Frischmilch 3,5%", 20, 10),
        "item_settings": {"frischmilch 3,5%": {"custom_display_name": "Milch"}},
    }
    other.import_data(old)
    assert other.data["aliases"] == {"milch": "frischmilch 3,5%"}
    assert other.data["name_links"] == {}


def test_damaged_answers_in_a_backup_do_not_stop_the_import() -> None:
    clean = validate_import_payload(
        {
            "purchases": [],
            "name_links": {"a": "x", "b": {"joined": "y"}, "": {}},
            "ai_dismissed": [["a"], "b", ["a", "b"]],
        }
    )
    assert list(clean["name_links"]) == ["b"]
    assert clean["name_links"]["b"]["joined"] == []
    assert clean["ai_dismissed"] == [["a", "b"]]


# --------------------------------------------------------------------------------------
# New names on the list
# --------------------------------------------------------------------------------------


async def test_new_name_on_the_list_is_asked_answered_and_taken_back(
    hass: HomeAssistant, hass_ws_client, register_todo_entity
) -> None:
    entry, _ = await _setup(
        hass,
        register_todo_entity,
        "Butter",
        purchases=[*_csv("Hofgut Markenbutter", 40, 30, 20, 10), *_csv("Landbutter", 35, 5)],
    )
    ws = _Client(await hass_ws_client(hass), entry.entry_id)
    (question,) = (await ws.result("get_state"))["name_questions"]
    assert (question["name"], question["on_list"], question["times"]) == ("Butter", True, 0)
    assert [c["name"] for c in question["candidates"]] == ["Hofgut Markenbutter", "Landbutter"]
    brand, farm = (c["item_key"] for c in question["candidates"])

    res = await ws.result("set_name_link", name_key="butter", item_keys=[brand])
    assert res == {"item_key": brand}
    (product,) = _shown(entry, "Butter")
    assert (product.item_key, product.on_open_list) == (brand, True)
    assert (await ws.result("get_state"))["name_questions"] == []

    # A second product belongs to it as well; then the first answer is taken back.
    await ws.result("set_name_link", name_key="butter", item_keys=[brand, farm])
    assert _shown(entry, "Butter")[0].purchase_days == 6
    await ws.result("set_name_link", name_key="butter", item_keys=[farm])
    assert _shown(entry, "Butter")[0].item_key == farm
    assert _shown(entry, "Hofgut Markenbutter")[0].purchase_days == 4

    await ws.result("set_name_link", name_key="butter", item_keys=[])
    assert _shown(entry, "Butter") == []
    assert len((await ws.result("get_state"))["name_questions"]) == 1

    await ws.result("set_name_link", name_key="butter", item_keys=[], own=True)
    assert (await ws.result("get_state"))["name_questions"] == []

    for key, products in (("gibt es nicht", [brand]), ("butter", ["x"])):
        answer = await ws("set_name_link", name_key=key, item_keys=products)
        assert answer["error"]["code"] == "invalid_link"
    # A failed change keeps the earlier answer.
    assert entry.runtime_data.store.data["name_links"]["butter"]["joined"] == []
    assert (await ws.result("get_state"))["name_questions"] == []


async def test_only_admins_see_and_answer_the_questions(
    hass: HomeAssistant, hass_ws_client, register_todo_entity
) -> None:
    entry, _ = await _setup(
        hass, register_todo_entity, "Butter", purchases=_csv("Hofgut Markenbutter", 20, 10)
    )
    user = MockUser(is_owner=False, groups=[]).add_to_hass(hass)
    token = hass.auth.async_create_access_token(
        await hass.auth.async_create_refresh_token(user, client_id="http://example.com/")
    )
    ws = _Client(await hass_ws_client(hass, access_token=token), entry.entry_id)
    assert (await ws.result("get_state"))["name_questions"] == []
    for command, data in (
        ("set_name_link", {"name_key": "butter", "item_keys": []}),
        ("ai_reset_dismissed", {}),
    ):
        assert (await ws(command, **data))["error"]["code"] == "unauthorized"


# --------------------------------------------------------------------------------------
# Suggestions for automations
# --------------------------------------------------------------------------------------


async def test_suggestions_as_action_and_sensor(hass: HomeAssistant, register_todo_entity) -> None:
    """Names in order of importance, without what is on the list or still unsure."""
    entry, _ = await _setup(
        hass,
        register_todo_entity,
        "Eier",
        purchases=[
            *_csv("Joghurt", 38, 31, 24, 17, 10),
            *_csv("Kaffee", 80, 52, 24),
            *_csv("Eier", 40, 30, 20, 11),
            *_csv("Honig", 40, 21),
        ],
    )
    answer = await hass.services.async_call(
        DOMAIN, "get_suggestions", {}, blocking=True, return_response=True
    )
    assert answer["names"] == ["Joghurt", "Kaffee"]
    assert answer["total"] == 2
    assert answer["items"][0] == {
        "item_key": "joghurt",
        "name": "Joghurt",
        "status": "overdue",
        "days_until_due": -3,
        "last_purchase": (dt_util.now().date() - timedelta(days=10)).isoformat(),
        "purchase_days": 5,
    }
    short = await hass.services.async_call(
        DOMAIN, "get_suggestions", {"limit": 1}, blocking=True, return_response=True
    )
    assert (short["names"], short["total"]) == (["Joghurt"], 2)

    sensors = {
        state.entity_id: state
        for state in hass.states.async_all("sensor")
        if state.entity_id.startswith("sensor.shopping_radar_einkauf")
    }
    (sensor,) = [s for eid, s in sensors.items() if eid.endswith("suggestions")]
    assert sensor.state == "2"
    assert sensor.attributes["products"] == ["Joghurt", "Kaffee"]
    # The counters are part of the same short list.
    snap = entry.runtime_data.coordinator.data
    assert snap.overdue_count + snap.due_soon_count == 2


@pytest.mark.parametrize("days_ago", [(40, 30, 20, 11), (40, 30)])
async def test_daily_push_only_adds_suggestions(
    hass: HomeAssistant, register_todo_entity, days_ago: tuple[int, ...]
) -> None:
    """The automatic push follows the short list: nothing after two purchases only."""
    entry, entity = await _setup(hass, register_todo_entity, purchases=_csv("Eier", *days_ago))
    pushed = await entry.runtime_data.coordinator.async_push_due_items(
        scope="overdue_and_due_soon", min_confidence="low"
    )
    assert pushed == (["Eier"] if len(days_ago) > 2 else [])
    assert len(entity.todo_items or []) == len(pushed)


def test_dates_are_relative_to_today() -> None:
    """Guard for the helper above: the newest purchase is the smallest number of days ago."""
    newest = max(p["datum"] for p in _csv("Eier", 5, 3))
    assert date.fromisoformat(newest) == dt_util.now().date() - timedelta(days=3)
