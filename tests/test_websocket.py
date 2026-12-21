"""Tests for WebSocket API: permissions, export/import, and reload-safe subscriptions."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant import config_entries
from homeassistant.components.todo import TodoItem, TodoItemStatus
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockUser

from custom_components.shopping_radar.const import CONF_TODO_ENTITY_ID, DOMAIN


async def _setup_entry(hass: HomeAssistant, entity_id: str):
    init = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    res = await hass.config_entries.flow.async_configure(
        init["flow_id"], {CONF_TODO_ENTITY_ID: entity_id}
    )
    await hass.async_block_till_done()
    return res["result"]


async def _recv_until_id(
    client: Any, target_id: int
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Read WS frames until the response with id == target_id arrives, collecting events."""
    events: list[dict[str, Any]] = []
    for _ in range(10):
        frame = await client.receive_json()
        if frame.get("id") == target_id and frame.get("type") == "result":
            return frame, events
        if frame.get("type") == "event":
            events.append(frame)
    raise AssertionError(f"Did not receive WS response for id={target_id}")


async def test_websocket_subscription_survives_entry_reload_and_export_import(
    hass: HomeAssistant,
    hass_ws_client,
    register_todo_entity,
) -> None:
    """Admin WS client subscribes across reloads and round-trips JSON export/import."""
    await register_todo_entity(
        "shopping_list",
        "Einkaufsliste",
        initial_items=[
            TodoItem(uid="item-1", summary="Gurken", status=TodoItemStatus.NEEDS_ACTION)
        ],
    )
    entry = await _setup_entry(hass, "todo.shopping_list")

    client = await hass_ws_client(hass)

    # 1. Subscribe to domain dispatcher events
    await client.send_json({"id": 1, "type": "shopping_radar/subscribe"})
    sub_res, _ = await _recv_until_id(client, 1)
    assert sub_res["success"] is True

    # 2. Reload the ConfigEntry while subscription is active!
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    # 3. Record manual purchase AFTER reload -> active subscription still receives event!
    await client.send_json(
        {
            "id": 2,
            "type": "shopping_radar/record_purchase",
            "entry_id": entry.entry_id,
            "summary": "Hafermilch",
            "purchase_date": "2026-12-01",
            "quantity": 1,
        }
    )
    rec_res, events = await _recv_until_id(client, 2)
    assert rec_res["success"] is True
    assert len(events) >= 1

    # 4. Export backup & test schema validation on import
    await client.send_json(
        {"id": 3, "type": "shopping_radar/export_data", "entry_id": entry.entry_id}
    )
    exp_res, _ = await _recv_until_id(client, 3)
    assert exp_res["success"] is True
    backup_payload = exp_res["result"]
    assert len(backup_payload["purchases"]) == 1

    # Invalid import payload rejected cleanly
    await client.send_json(
        {
            "id": 4,
            "type": "shopping_radar/import_data",
            "entry_id": entry.entry_id,
            "payload": {"purchases": [{"datum": "not-a-date", "raw_summary": "X"}]},
        }
    )
    bad_imp, _ = await _recv_until_id(client, 4)
    assert bad_imp["success"] is False
    assert bad_imp["error"]["code"] == "invalid_import"

    # Valid import succeeds
    await client.send_json(
        {
            "id": 5,
            "type": "shopping_radar/import_data",
            "entry_id": entry.entry_id,
            "payload": backup_payload,
        }
    )
    good_imp, _ = await _recv_until_id(client, 5)
    assert good_imp["success"] is True
    await client.close()


async def test_websocket_household_user_vs_admin_permissions(
    hass: HomeAssistant,
    hass_ws_client,
    register_todo_entity,
) -> None:
    """Non-admin household users can record/snooze/add, but admin-only commands reject them."""
    await register_todo_entity("shopping_list", "Einkaufsliste")
    entry = await _setup_entry(hass, "todo.shopping_list")

    household_user = MockUser(is_owner=False, groups=[]).add_to_hass(hass)
    assert household_user.is_admin is False
    refresh_token = await hass.auth.async_create_refresh_token(
        household_user, client_id="http://example.com/"
    )
    user_token = hass.auth.async_create_access_token(refresh_token)

    client = await hass_ws_client(hass, access_token=user_token)

    # Household user CAN read state (with is_admin=False) and record/snooze
    await client.send_json(
        {"id": 10, "type": "shopping_radar/get_state", "entry_id": entry.entry_id}
    )
    st, _ = await _recv_until_id(client, 10)
    assert st["success"] is True
    assert st["result"]["is_admin"] is False

    await client.send_json(
        {
            "id": 11,
            "type": "shopping_radar/record_purchase",
            "entry_id": entry.entry_id,
            "summary": "Milch",
        }
    )
    rec, _ = await _recv_until_id(client, 11)
    assert rec["success"] is True

    # Household user CANNOT call admin-only commands
    for idx, cmd in enumerate(
        [
            {
                "type": "shopping_radar/update_item",
                "entry_id": entry.entry_id,
                "item_key": "milch",
                "ignored": True,
            },
            {
                "type": "shopping_radar/merge_items",
                "entry_id": entry.entry_id,
                "source_key": "a",
                "target_key": "b",
            },
            {
                "type": "shopping_radar/export_data",
                "entry_id": entry.entry_id,
            },
            {
                "type": "shopping_radar/import_data",
                "entry_id": entry.entry_id,
                "payload": {"purchases": []},
            },
        ],
        start=20,
    ):
        await client.send_json({"id": idx, **cmd})
        resp, _ = await _recv_until_id(client, idx)
        assert resp["success"] is False
        assert resp["error"]["code"] == "unauthorized"

    # Validation checks: out-of-range quantity and future purchase_date must be rejected
    await client.send_json(
        {
            "id": 30,
            "type": "shopping_radar/record_purchase",
            "entry_id": entry.entry_id,
            "summary": "Milch",
            "quantity": 0,
        }
    )
    bad_qty, _ = await _recv_until_id(client, 30)
    assert bad_qty["success"] is False

    future_day = (dt_util.now().date() + timedelta(days=3)).isoformat()
    await client.send_json(
        {
            "id": 31,
            "type": "shopping_radar/record_purchase",
            "entry_id": entry.entry_id,
            "summary": "Milch",
            "purchase_date": future_day,
        }
    )
    bad_dt, _ = await _recv_until_id(client, 31)
    assert bad_dt["success"] is False
    assert bad_dt["error"]["code"] == "invalid_input"

    # Household user also CANNOT call update_options or ai_suggest_merges
    for idx, cmd in enumerate(
        [
            {
                "type": "shopping_radar/update_options",
                "entry_id": entry.entry_id,
                "append_source_tag": True,
            },
            {
                "type": "shopping_radar/ai_suggest_merges",
                "entry_id": entry.entry_id,
                "ai_entity_id": "ai_task.local",
            },
            {
                "type": "shopping_radar/ai_dismiss",
                "entry_id": entry.entry_id,
                "source_key": "a",
                "target_key": "b",
            },
        ],
        start=40,
    ):
        await client.send_json({"id": idx, **cmd})
        resp, _ = await _recv_until_id(client, idx)
        assert resp["success"] is False
        assert resp["error"]["code"] == "unauthorized"

    await client.close()


async def test_websocket_settings_source_tag_roundtrip_and_local_ai_suggestions(
    hass: HomeAssistant,
    hass_ws_client,
    register_todo_entity,
) -> None:
    """Enabling append_source_tag appends suffix without duplicates, and AI merges work."""
    hass.config.language = "de"
    todo_entity = await register_todo_entity("wocheneinkauf", "Wocheneinkauf")
    entry = await _setup_entry(hass, "todo.wocheneinkauf")

    # Register mock local AI Task entity + built-in rule-based conversation entity
    hass.states.async_set("ai_task.ollama_lokal", "idle", {"friendly_name": "Ollama Lokal"})
    hass.states.async_set(
        "conversation.home_assistant", "idle", {"friendly_name": "Home Assistant"}
    )

    async def _mock_ai_generate_data(call: ServiceCall) -> dict[str, Any]:
        assert call.data["entity_id"] == "ai_task.ollama_lokal"
        return {
            "conversation_id": "c-1",
            "data": (
                "<think>Prüfe Produkte...</think>\n```json\n"
                '[{"source_key":"spüli","target_key":"spülmittel",'
                '"suggested_name":"Spülmittel","reason":"Abkürzung"},'
                '{"source_key":"gibts_nicht","target_key":"spülmittel","reason":"Halluzination"}]\n'
                "```"
            ),
        }

    hass.services.async_register(
        "ai_task",
        "generate_data",
        _mock_ai_generate_data,
        supports_response=SupportsResponse.ONLY,
    )

    client = await hass_ws_client(hass)

    # 1. Seed two products ('Spülmittel' and 'Spüli')
    for idx, name in enumerate(("Spülmittel", "Spüli"), start=1):
        await client.send_json(
            {
                "id": idx,
                "type": "shopping_radar/record_purchase",
                "entry_id": entry.entry_id,
                "summary": name,
                "purchase_date": "2026-12-10",
            }
        )
        r, _ = await _recv_until_id(client, idx)
        assert r["success"] is True

    # 2. Enable append_source_tag via shopping_radar/update_options
    await client.send_json(
        {
            "id": 10,
            "type": "shopping_radar/update_options",
            "entry_id": entry.entry_id,
            "append_source_tag": True,
        }
    )
    opt_res, _ = await _recv_until_id(client, 10)
    assert opt_res["success"] is True
    assert opt_res["result"]["options"]["append_source_tag"] is True

    # 3. Add 'spülmittel' to list -> must receive '(von Shopping Radar)' AND match on_open_list!
    await client.send_json(
        {
            "id": 11,
            "type": "shopping_radar/add_to_list",
            "entry_id": entry.entry_id,
            "item_keys": ["spülmittel"],
        }
    )
    add_res, _ = await _recv_until_id(client, 11)
    assert add_res["success"] is True
    assert add_res["result"]["added"] == ["Spülmittel (von Shopping Radar)"]

    # Attempting to add again must skip as duplicate (matching strips '(von Einkaufsradar)')!
    await client.send_json(
        {
            "id": 12,
            "type": "shopping_radar/add_to_list",
            "entry_id": entry.entry_id,
            "item_keys": ["spülmittel"],
        }
    )
    dup_res, _ = await _recv_until_id(client, 12)
    assert dup_res["result"]["added"] == []
    assert dup_res["result"]["skipped_existing"] == ["Spülmittel"]

    # Checking off 'Spülmittel (von Einkaufsradar)' records buy under 'spülmittel', no duplicate!
    added_uid = todo_entity._attr_todo_items[0].uid
    await hass.services.async_call(
        "todo",
        "update_item",
        {"entity_id": "todo.wocheneinkauf", "item": added_uid, "status": "completed"},
        blocking=True,
    )
    await hass.async_block_till_done()

    await client.send_json(
        {"id": 13, "type": "shopping_radar/get_state", "entry_id": entry.entry_id}
    )
    st_res, _ = await _recv_until_id(client, 13)
    st_data = st_res["result"]
    # Only 'ai_task.ollama_lokal' listed (rule-based 'conversation.home_assistant' filtered out)
    assert [a["entity_id"] for a in st_data["ai_agents"]] == ["ai_task.ollama_lokal"]
    spuelmittel_fc = next(f for f in st_data["forecasts"] if f["item_key"] == "spülmittel")
    assert spuelmittel_fc["total_purchases"] == 2
    assert spuelmittel_fc["display_name"] == "Spülmittel"

    # 4. Run on-demand local AI merge suggestions
    await client.send_json(
        {
            "id": 14,
            "type": "shopping_radar/ai_suggest_merges",
            "entry_id": entry.entry_id,
            "ai_entity_id": "ai_task.ollama_lokal",
        }
    )
    ai_res, _ = await _recv_until_id(client, 14)
    assert ai_res["success"] is True
    # The scan only starts here and runs in the background (this mock AI answers at once)
    assert ai_res["result"]["job"]["state"] in ("running", "done")
    assert ai_res["result"]["job"]["ai_entity_id"] == "ai_task.ollama_lokal"
    await hass.async_block_till_done(wait_background_tasks=True)

    await client.send_json(
        {"id": 15, "type": "shopping_radar/get_state", "entry_id": entry.entry_id}
    )
    st_res, _ = await _recv_until_id(client, 15)
    job = st_res["result"]["ai_job"]
    assert job["state"] == "done"
    assert job["finished_at"]
    result = job["result"]
    sugs = result["suggestions"]
    assert len(sugs) == 1
    assert sugs[0]["source_key"] == "spüli"
    assert sugs[0]["target_key"] == "spülmittel"
    # The hallucinated product is reported, not silently dropped
    assert result["status"] == "ok"
    assert result["proposed"] == 2
    assert result["discarded"] == [
        {"source": "gibts_nicht", "target": "spülmittel", "why": "unknown"}
    ]
    assert result["sent"] == job["checked"]

    # A dismissed suggestion stays hidden in the kept outcome
    await client.send_json(
        {
            "id": 16,
            "type": "shopping_radar/ai_dismiss",
            "entry_id": entry.entry_id,
            "source_key": "spüli",
            "target_key": "spülmittel",
        }
    )
    dis_res, _ = await _recv_until_id(client, 16)
    assert dis_res["success"] is True
    await client.send_json(
        {"id": 17, "type": "shopping_radar/get_state", "entry_id": entry.entry_id}
    )
    st_res, _ = await _recv_until_id(client, 17)
    assert st_res["result"]["ai_job"]["result"]["suggestions"] == []

    await client.close()
