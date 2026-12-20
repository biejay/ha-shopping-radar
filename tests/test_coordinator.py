"""Integration tests for Coordinator: events, Todoist batches, undo, bulk guard, rename."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from homeassistant import config_entries
from homeassistant.components.todo import TodoItem, TodoItemStatus
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.einkaufsradar.const import (
    CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE,
    CONF_TODO_ENTITY_ID,
    DOMAIN,
)
from custom_components.einkaufsradar.coordinator import apply_snapshot_transition


async def _create_entry(
    hass: HomeAssistant,
    entity_id: str,
    *,
    disappearance_mode: bool = False,
):
    init = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    res = await hass.config_entries.flow.async_configure(
        init["flow_id"],
        {
            CONF_TODO_ENTITY_ID: entity_id,
            CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE: disappearance_mode,
        },
    )
    await hass.async_block_till_done()
    return res["result"]


async def test_baseline_ignores_old_completed_and_tracks_live_state_changed_and_reported(
    hass: HomeAssistant,
    register_todo_entity,
) -> None:
    """Initial completed items are baseline-only; state_changed and state_reported record buys."""
    todo_entity = await register_todo_entity(
        "einkauf",
        "Einkauf",
        initial_items=[
            TodoItem(uid="old-1", summary="Alter Käse", status=TodoItemStatus.COMPLETED),
            TodoItem(
                uid="open-1", summary="Milch", status=TodoItemStatus.NEEDS_ACTION, description="2"
            ),
            TodoItem(uid="open-2", summary="Brot", status=TodoItemStatus.NEEDS_ACTION),
        ],
    )

    entry = await _create_entry(hass, "todo.einkauf")
    store = entry.runtime_data.store

    # Baseline seeded -> 0 purchases from pre-existing "old-1"
    assert store.data["baseline_seeded_at"] is not None
    assert len(store.data["purchases"]) == 0

    # 1. Check off "open-1" (Milch, description="2") -> fires state_changed (2 -> 1)
    await hass.services.async_call(
        "todo",
        "update_item",
        {"entity_id": "todo.einkauf", "item": "open-1", "status": "completed"},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert len(store.data["purchases"]) == 1
    assert store.data["purchases"][0]["raw_summary"] == "Milch"
    assert store.data["purchases"][0]["quantity"] == 2.0

    # 2. Simultaneous check-off of "open-2" + addition of "open-3" in one cloud sync:
    #    Open item count stays 1 -> 1 (fires EVENT_STATE_REPORTED, NOT EVENT_STATE_CHANGED!)
    todo_entity.set_items_direct(
        [
            TodoItem(uid="old-1", summary="Alter Käse", status=TodoItemStatus.COMPLETED),
            TodoItem(
                uid="open-1", summary="Milch", status=TodoItemStatus.COMPLETED, description="2"
            ),
            TodoItem(uid="open-2", summary="Brot", status=TodoItemStatus.COMPLETED),
            TodoItem(uid="open-3", summary="Äpfel", status=TodoItemStatus.NEEDS_ACTION),
        ]
    )
    await hass.async_block_till_done()

    assert len(store.data["purchases"]) == 2
    assert store.data["purchases"][1]["raw_summary"] == "Brot"


def test_bulk_unknown_guard_vs_todoist_shopping_trip_batch_and_undo() -> None:
    """Unknown completed floods skip; 8/12 vanished Todoist items record as a batch."""
    t0 = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)
    d0 = date(2026, 12, 20)

    # Part A: Standard mode bulk unknown completed UIDs (>5 and >30%) -> 0 fake purchases
    store_std: dict = {}
    apply_snapshot_transition(
        store_std,
        [{"uid": "u1", "summary": "Milch", "description": None, "status": "needs_action"}],
        disappearance_counts_as_purchase=False,
        today=d0,
        now_utc=t0,
    )
    flood_items = [
        {"uid": "u1", "summary": "Milch", "description": None, "status": "needs_action"},
        *[
            {"uid": f"ext-{i}", "summary": f"Alt {i}", "description": None, "status": "completed"}
            for i in range(8)
        ],
    ]
    res_flood = apply_snapshot_transition(
        store_std,
        flood_items,
        disappearance_counts_as_purchase=False,
        today=d0,
        now_utc=t0 + timedelta(minutes=1),
    )
    assert res_flood["bulk_resync_skipped"] == 8
    assert len(store_std["purchases"]) == 0

    # Part B: Todoist mode: 12 open items on list -> user checks off 8 in store -> single cloud poll
    store_td: dict = {}
    initial_12 = [
        {"uid": f"td-{i}", "summary": f"Artikel {i}", "description": None, "status": "needs_action"}
        for i in range(12)
    ]
    apply_snapshot_transition(
        store_td,
        initial_12,
        disappearance_counts_as_purchase=True,
        today=d0,
        now_utc=t0,
    )
    # 8 items vanish in one poll (4 remain open)
    remaining_4 = initial_12[8:]
    res_trip = apply_snapshot_transition(
        store_td,
        remaining_4,
        disappearance_counts_as_purchase=True,
        today=d0,
        now_utc=t0 + timedelta(minutes=3),
    )
    assert len(res_trip["recorded"]) == 8
    assert res_trip["batch_id"] is not None
    assert len(store_td["purchases"]) == 8
    assert all(p["batch_id"] == res_trip["batch_id"] for p in store_td["purchases"])


def test_ten_minute_undo_window_in_both_modes_vs_later_reuse() -> None:
    """Check off -> uncheck <=10m -> check off leaves 1 buy; >10m preserves old buy."""
    t0 = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
    d0 = date(2026, 12, 20)

    # 1. Standard mode: check off -> uncheck after 2 min -> check off after 4 min == 1 purchase
    st: dict = {}
    apply_snapshot_transition(
        st,
        [{"uid": "m1", "summary": "Milch", "description": None, "status": "needs_action"}],
        disappearance_counts_as_purchase=False,
        today=d0,
        now_utc=t0,
    )
    apply_snapshot_transition(
        st,
        [{"uid": "m1", "summary": "Milch", "description": None, "status": "completed"}],
        disappearance_counts_as_purchase=False,
        today=d0,
        now_utc=t0 + timedelta(minutes=1),
    )
    assert len(st["purchases"]) == 1

    # Accidental tap undone 2 minutes later
    apply_snapshot_transition(
        st,
        [{"uid": "m1", "summary": "Milch", "description": None, "status": "needs_action"}],
        disappearance_counts_as_purchase=False,
        today=d0,
        now_utc=t0 + timedelta(minutes=3),
    )
    assert len(st["purchases"]) == 0

    # Checked off for real 1 minute later
    apply_snapshot_transition(
        st,
        [{"uid": "m1", "summary": "Milch", "description": None, "status": "completed"}],
        disappearance_counts_as_purchase=False,
        today=d0,
        now_utc=t0 + timedelta(minutes=4),
    )
    assert len(st["purchases"]) == 1

    # 2 days later user unchecks the old completed item to reuse it -> old purchase preserved!
    apply_snapshot_transition(
        st,
        [{"uid": "m1", "summary": "Milch", "description": None, "status": "needs_action"}],
        disappearance_counts_as_purchase=False,
        today=date(2026, 12, 22),
        now_utc=t0 + timedelta(days=2),
    )
    assert len(st["purchases"]) == 1

    # 2. Todoist mode: open -> vanished -> reappears open within 5 min -> purchase undone!
    td: dict = {}
    apply_snapshot_transition(
        td,
        [{"uid": "t1", "summary": "Eier", "description": None, "status": "needs_action"}],
        disappearance_counts_as_purchase=True,
        today=d0,
        now_utc=t0,
    )
    apply_snapshot_transition(
        td,
        [],
        disappearance_counts_as_purchase=True,
        today=d0,
        now_utc=t0 + timedelta(minutes=1),
    )
    assert len(td["purchases"]) == 1

    apply_snapshot_transition(
        td,
        [{"uid": "t1", "summary": "Eier", "description": None, "status": "needs_action"}],
        disappearance_counts_as_purchase=True,
        today=d0,
        now_utc=t0 + timedelta(minutes=5),
    )
    assert len(td["purchases"]) == 0


async def test_entity_rename_reloads_and_preserves_tracking_plus_unavailable_guard(
    hass: HomeAssistant,
    register_todo_entity,
) -> None:
    """Renaming watched todo.* entity reloads entry and continues tracking on new entity_id."""
    await register_todo_entity(
        "alt_liste",
        "Wocheneinkauf",
        initial_items=[
            TodoItem(uid="u-1", summary="Butter", status=TodoItemStatus.NEEDS_ACTION),
        ],
    )

    entry = await _create_entry(hass, "todo.alt_liste")

    # Transient unavailable state must NOT wipe snapshot or trigger false transitions
    hass.states.async_set("todo.alt_liste", STATE_UNAVAILABLE)
    await hass.async_block_till_done()
    assert len(entry.runtime_data.store.data["list_snapshot"]) == 1

    # Rename todo.alt_liste -> todo.neu_liste in Entity Registry
    ent_reg = er.async_get(hass)
    ent_reg.async_update_entity("todo.alt_liste", new_entity_id="todo.neu_liste")
    await hass.async_block_till_done()

    assert entry.runtime_data.coordinator.todo_entity_id == "todo.neu_liste"

    # Check off item on the renamed entity_id -> purchase must be recorded!
    await hass.services.async_call(
        "todo",
        "update_item",
        {"entity_id": "todo.neu_liste", "item": "u-1", "status": "completed"},
        blocking=True,
    )
    await hass.async_block_till_done()

    assert len(entry.runtime_data.store.data["purchases"]) == 1
    assert entry.runtime_data.store.data["purchases"][0]["raw_summary"] == "Butter"
