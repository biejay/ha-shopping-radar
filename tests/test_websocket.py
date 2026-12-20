"""Tests for WebSocket API: permissions, export/import, and reload-safe subscriptions."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant import config_entries
from homeassistant.components.todo import TodoItem, TodoItemStatus
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockUser

from custom_components.einkaufsradar.const import CONF_TODO_ENTITY_ID, DOMAIN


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
    await client.send_json({"id": 1, "type": "einkaufsradar/subscribe"})
    sub_res, _ = await _recv_until_id(client, 1)
    assert sub_res["success"] is True

    # 2. Reload the ConfigEntry while subscription is active!
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    # 3. Record manual purchase AFTER reload -> active subscription still receives event!
    await client.send_json(
        {
            "id": 2,
            "type": "einkaufsradar/record_purchase",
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
        {"id": 3, "type": "einkaufsradar/export_data", "entry_id": entry.entry_id}
    )
    exp_res, _ = await _recv_until_id(client, 3)
    assert exp_res["success"] is True
    backup_payload = exp_res["result"]
    assert len(backup_payload["purchases"]) == 1

    # Invalid import payload rejected cleanly
    await client.send_json(
        {
            "id": 4,
            "type": "einkaufsradar/import_data",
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
            "type": "einkaufsradar/import_data",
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
        {"id": 10, "type": "einkaufsradar/get_state", "entry_id": entry.entry_id}
    )
    st, _ = await _recv_until_id(client, 10)
    assert st["success"] is True
    assert st["result"]["is_admin"] is False

    await client.send_json(
        {
            "id": 11,
            "type": "einkaufsradar/record_purchase",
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
                "type": "einkaufsradar/update_item",
                "entry_id": entry.entry_id,
                "item_key": "milch",
                "ignored": True,
            },
            {
                "type": "einkaufsradar/merge_items",
                "entry_id": entry.entry_id,
                "source_key": "a",
                "target_key": "b",
            },
            {
                "type": "einkaufsradar/export_data",
                "entry_id": entry.entry_id,
            },
            {
                "type": "einkaufsradar/import_data",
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
            "type": "einkaufsradar/record_purchase",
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
            "type": "einkaufsradar/record_purchase",
            "entry_id": entry.entry_id,
            "summary": "Milch",
            "purchase_date": future_day,
        }
    )
    bad_dt, _ = await _recv_until_id(client, 31)
    assert bad_dt["success"] is False
    assert bad_dt["error"]["code"] == "invalid_input"

    await client.close()
