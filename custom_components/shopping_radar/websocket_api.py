"""WebSocket API for the Shopping Radar sidebar panel and Lovelace teaser card."""

from __future__ import annotations

from datetime import date
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect

from .ai_assist import list_available_ai_agents
from .const import (
    CONF_AI_ENTITY_ID,
    CONF_APPEND_SOURCE_TAG,
    CONF_AUTO_PUSH_ENABLED,
    CONF_AUTO_PUSH_MIN_CONFIDENCE,
    CONF_AUTO_PUSH_SCOPE,
    CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE,
    CONF_IGNORE_LONG_GAPS,
    CONF_MAX_DUE_SOON_DAYS,
    CONF_MAX_IQR_RATIO,
    CONF_MAX_MISSED_CYCLES,
    CONF_QUANTITY_FACTOR_ENABLED,
    DEFAULT_AI_ENTITY_ID,
    DEFAULT_APPEND_SOURCE_TAG,
    DEFAULT_AUTO_PUSH_ENABLED,
    DEFAULT_AUTO_PUSH_MIN_CONFIDENCE,
    DEFAULT_AUTO_PUSH_SCOPE,
    DEFAULT_DISAPPEARANCE_COUNTS_AS_PURCHASE,
    DEFAULT_IGNORE_LONG_GAPS,
    DEFAULT_MAX_DUE_SOON_DAYS,
    DEFAULT_MAX_IQR_RATIO,
    DEFAULT_MAX_MISSED_CYCLES,
    DEFAULT_QUANTITY_FACTOR_ENABLED,
    DOMAIN,
    SIGNAL_UPDATED,
    VALID_CONFIDENCE_TIERS,
    VALID_PUSH_SCOPES,
)
from .csv_import import CsvImportError, build_request
from .matching import normalize_and_extract, resolve_canonical_key


def _serialize_entry_options(entry: Any) -> dict[str, Any]:
    """Return normalized options dict for the Panel Settings tab."""
    opts = dict(entry.options)
    return {
        CONF_APPEND_SOURCE_TAG: bool(
            opts.get(CONF_APPEND_SOURCE_TAG, DEFAULT_APPEND_SOURCE_TAG)
        ),
        CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE: bool(
            opts.get(
                CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE,
                DEFAULT_DISAPPEARANCE_COUNTS_AS_PURCHASE,
            )
        ),
        CONF_AUTO_PUSH_ENABLED: bool(
            opts.get(CONF_AUTO_PUSH_ENABLED, DEFAULT_AUTO_PUSH_ENABLED)
        ),
        CONF_AUTO_PUSH_SCOPE: str(opts.get(CONF_AUTO_PUSH_SCOPE, DEFAULT_AUTO_PUSH_SCOPE)),
        CONF_AUTO_PUSH_MIN_CONFIDENCE: str(
            opts.get(CONF_AUTO_PUSH_MIN_CONFIDENCE, DEFAULT_AUTO_PUSH_MIN_CONFIDENCE)
        ),
        CONF_MAX_DUE_SOON_DAYS: int(
            opts.get(CONF_MAX_DUE_SOON_DAYS, DEFAULT_MAX_DUE_SOON_DAYS)
        ),
        CONF_MAX_MISSED_CYCLES: float(
            opts.get(CONF_MAX_MISSED_CYCLES, DEFAULT_MAX_MISSED_CYCLES)
        ),
        CONF_MAX_IQR_RATIO: float(opts.get(CONF_MAX_IQR_RATIO, DEFAULT_MAX_IQR_RATIO)),
        CONF_QUANTITY_FACTOR_ENABLED: bool(
            opts.get(CONF_QUANTITY_FACTOR_ENABLED, DEFAULT_QUANTITY_FACTOR_ENABLED)
        ),
        CONF_IGNORE_LONG_GAPS: bool(opts.get(CONF_IGNORE_LONG_GAPS, DEFAULT_IGNORE_LONG_GAPS)),
        CONF_AI_ENTITY_ID: str(opts.get(CONF_AI_ENTITY_ID, DEFAULT_AI_ENTITY_ID) or ""),
    }


def _loaded_entries(hass: HomeAssistant) -> list[Any]:
    """Return all currently loaded Shopping Radar config entries."""
    return list(hass.config_entries.async_loaded_entries(DOMAIN))


def _resolve_target_entry(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg_id: int,
    entry_id: str | None,
    *,
    allow_default: bool = False,
) -> Any | None:
    """Validate and return a loaded Shopping Radar ConfigEntry, or send a WS error."""
    if entry_id:
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
            connection.send_error(
                msg_id,
                "entry_not_loaded",
                "Shopping Radar config entry not found or not loaded.",
            )
            return None
        return entry

    if not allow_default:
        entries = _loaded_entries(hass)
        if len(entries) > 1:
            connection.send_error(
                msg_id,
                "entry_id_required",
                "Several Shopping Radar lists are configured; please pass entry_id.",
            )
            return None

    entries = _loaded_entries(hass)
    if not entries:
        connection.send_error(
            msg_id,
            "no_entries",
            "No Shopping Radar config entries are currently configured.",
        )
        return None
    return entries[0]


def _serialize_entries_summary(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Build compact metadata list of all loaded Shopping Radar entries for list switchers."""
    out: list[dict[str, Any]] = []
    for entry in _loaded_entries(hass):
        snap = entry.runtime_data.coordinator.data
        out.append(
            {
                "entry_id": entry.entry_id,
                "title": entry.title,
                "todo_entity_id": snap.todo_entity_id,
                "entity_available": snap.entity_available,
                "overdue_count": snap.overdue_count,
                "due_soon_count": snap.due_soon_count,
                "suggestion_count": len(snap.suggestions),
                "tracked_count": snap.tracked_count,
            }
        )
    return out


def _serialize_recent_purchases(entry: Any, limit: int = 200) -> list[dict[str, Any]]:
    """Return newest active purchases annotated with canonical key and display name."""
    store = entry.runtime_data.store
    snap = entry.runtime_data.coordinator.data
    aliases = store.data.get("aliases", {})
    display_by_key = {f.item_key: f.display_name for f in snap.forecasts}

    # CSV imports can add tens of thousands of rows; they would push every real purchase out of
    # the newest-200 window, so they are shown as one summary line per import instead.
    active = [
        p
        for p in store.data.get("purchases", [])
        if p.get("status", "active") == "active" and p.get("source") != "csv"
    ]
    recent = list(reversed(active[-limit:]))

    annotated: list[dict[str, Any]] = []
    for p in recent:
        parsed = normalize_and_extract(
            str(p.get("raw_summary") or ""),
            p.get("raw_description"),
        )
        canon = resolve_canonical_key(parsed.canonical_key, aliases)
        annotated.append(
            {
                "id": p.get("id"),
                "datum": p.get("datum"),
                "recorded_at": p.get("recorded_at"),
                "raw_summary": p.get("raw_summary"),
                "raw_description": p.get("raw_description"),
                "quantity": p.get("quantity", 1.0),
                "batch_id": p.get("batch_id"),
                "entered_name": parsed.clean_display,
                "source": p.get("source", "auto"),
                "item_key": canon,
                "display_name": display_by_key.get(canon, parsed.clean_display),
            }
        )
    return annotated


@callback
def async_register_websocket_commands(hass: HomeAssistant) -> None:
    """Register all Shopping Radar WebSocket commands once per Home Assistant instance."""
    websocket_api.async_register_command(hass, ws_list_entries)
    websocket_api.async_register_command(hass, ws_get_state)
    websocket_api.async_register_command(hass, ws_subscribe)
    websocket_api.async_register_command(hass, ws_add_to_list)
    websocket_api.async_register_command(hass, ws_snooze_item)
    websocket_api.async_register_command(hass, ws_record_purchase)
    websocket_api.async_register_command(hass, ws_delete_purchase)
    websocket_api.async_register_command(hass, ws_undo_batch)
    websocket_api.async_register_command(hass, ws_update_item)
    websocket_api.async_register_command(hass, ws_merge_items)
    websocket_api.async_register_command(hass, ws_unmerge_alias)
    websocket_api.async_register_command(hass, ws_set_name_link)
    websocket_api.async_register_command(hass, ws_export_data)
    websocket_api.async_register_command(hass, ws_import_data)
    websocket_api.async_register_command(hass, ws_csv_preview)
    websocket_api.async_register_command(hass, ws_csv_import)
    websocket_api.async_register_command(hass, ws_csv_undo)
    websocket_api.async_register_command(hass, ws_update_options)
    websocket_api.async_register_command(hass, ws_ai_suggest_merges)
    websocket_api.async_register_command(hass, ws_ai_dismiss)
    websocket_api.async_register_command(hass, ws_ai_reset_dismissed)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/list_entries",
    }
)
@callback
def ws_list_entries(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """List all loaded Shopping Radar config entries."""
    connection.send_result(
        msg["id"],
        {
            "entries": _serialize_entries_summary(hass),
            "is_admin": bool(connection.user and connection.user.is_admin),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/get_state",
        vol.Optional("entry_id"): vol.Any(str, None),
    }
)
@callback
def ws_get_state(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return full dashboard state for a selected (or default) Shopping Radar entry."""
    entries_summary = _serialize_entries_summary(hass)
    is_admin = bool(connection.user and connection.user.is_admin)

    if not entries_summary:
        connection.send_result(
            msg["id"],
            {
                "entries": [],
                "is_admin": is_admin,
                "selected_entry_id": None,
                "ai_agents": list_available_ai_agents(hass),
            },
        )
        return

    entry = _resolve_target_entry(
        hass, connection, msg["id"], msg.get("entry_id"), allow_default=True
    )
    if entry is None:
        return

    coord = entry.runtime_data.coordinator
    store = entry.runtime_data.store
    snap = coord.data

    connection.send_result(
        msg["id"],
        {
            "entries": entries_summary,
            "is_admin": is_admin,
            "selected_entry_id": entry.entry_id,
            "title": snap.title,
            "todo_entity_id": snap.todo_entity_id,
            "entity_available": snap.entity_available,
            "open_items_count": snap.open_items_count,
            "disappearance_counts_as_purchase": coord.disappearance_counts_as_purchase,
            "append_source_tag": coord.append_source_tag,
            "options": _serialize_entry_options(entry),
            "ai_agents": list_available_ai_agents(hass),
            "show_todoist_hint": snap.show_todoist_hint,
            "counts": {
                "suggested": len(snap.suggestions),
                "overdue": snap.overdue_count,
                "due_soon": snap.due_soon_count,
                "ok": snap.ok_count,
                "learning": snap.learning_count,
                "tracked": snap.tracked_count,
            },
            "forecasts": [f.to_dict() for f in snap.forecasts],
            "purchases": _serialize_recent_purchases(entry),
            "aliases": dict(store.data.get("aliases", {})),
            # "New on your list: ... Is this ...?" (only admins can answer)
            "name_questions": coord.name_questions() if is_admin else [],
            "csv_imports": list(reversed(store.data.get("csv_imports", []))),
            "csv_mappings": dict(store.data.get("csv_mappings", {})),
            "events": list(reversed(store.data.get("events", [])[-25:])),
            # Outcome of the last AI scan, or the running one (admins only)
            "ai_job": entry.runtime_data.ai_scan.serialize(snap.forecasts) if is_admin else None,
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/subscribe",
    }
)
@callback
def ws_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """
    Subscribe to domain-wide update events via Home Assistant dispatcher.

    Binding to SIGNAL_UPDATED instead of a single Coordinator instance guarantees
    that live panel subscriptions survive ConfigEntry reloads seamlessly.
    """
    sub_id = msg["id"]

    @callback
    def _forward_update(updated_entry_id: str | None = None) -> None:
        connection.send_message(
            websocket_api.event_message(
                sub_id,
                {"entry_id": updated_entry_id},
            )
        )

    connection.subscriptions[sub_id] = async_dispatcher_connect(
        hass, SIGNAL_UPDATED, _forward_update
    )
    connection.send_result(sub_id)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/add_to_list",
        vol.Required("entry_id"): str,
        vol.Required("item_keys"): [str],
        vol.Optional("quantity"): vol.Any(
            vol.All(vol.Coerce(int), vol.Range(min=1, max=99)), None
        ),
    }
)
@websocket_api.async_response
async def ws_add_to_list(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Add one or more suggested items to the linked todo.* list (all household users)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    result = await entry.runtime_data.coordinator.async_add_items_to_todo(
        msg["item_keys"], quantity=msg.get("quantity")
    )
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/snooze_item",
        vol.Required("entry_id"): str,
        vol.Required("item_key"): str,
        vol.Required("days"): vol.Coerce(int),
    }
)
@websocket_api.async_response
async def ws_snooze_item(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Snooze (or unsnooze with days<=0) a product suggestion (all household users)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    until = await entry.runtime_data.coordinator.async_snooze_item(msg["item_key"], msg["days"])
    connection.send_result(msg["id"], {"snoozed_until": until})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/record_purchase",
        vol.Required("entry_id"): str,
        vol.Required("summary"): str,
        vol.Optional("purchase_date"): vol.Any(str, None),
        vol.Optional("quantity", default=1.0): vol.All(
            vol.Coerce(float), vol.Range(min=0.1, max=999.0)
        ),
    }
)
@websocket_api.async_response
async def ws_record_purchase(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Manually record an off-list or historical purchase (all household users)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return

    parsed_date: date | None = None
    if msg.get("purchase_date"):
        try:
            parsed_date = date.fromisoformat(str(msg["purchase_date"]).strip()[:10])
        except ValueError:
            connection.send_error(msg["id"], "invalid_date", "Purchase date must be YYYY-MM-DD.")
            return

    try:
        record = await entry.runtime_data.coordinator.async_record_manual_purchase(
            summary=msg["summary"],
            purchase_date=parsed_date,
            quantity=msg["quantity"],
        )
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_input", str(err))
        return

    # Tell the panel which product the purchase counts towards (spellings are merged silently
    # by the matcher, e.g. "Bio Bananen" -> "Bananen").
    coordinator = entry.runtime_data.coordinator
    parsed = normalize_and_extract(record["raw_summary"])
    key = resolve_canonical_key(
        parsed.canonical_key, entry.runtime_data.store.data.get("aliases", {})
    )
    display = next(
        (f.display_name for f in coordinator.data.forecasts if f.item_key == key),
        parsed.clean_display,
    )
    connection.send_result(
        msg["id"],
        {
            "purchase": record,
            "item_key": key,
            "display_name": display,
            "entered_name": parsed.clean_display,
            "merged": parsed.clean_display.strip().lower() != display.strip().lower(),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/delete_purchase",
        vol.Required("entry_id"): str,
        vol.Required("purchase_id"): str,
    }
)
@websocket_api.async_response
async def ws_delete_purchase(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete a single purchase entry (all household users)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    deleted = await entry.runtime_data.coordinator.async_delete_purchase(msg["purchase_id"])
    connection.send_result(msg["id"], {"deleted": deleted})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/undo_batch",
        vol.Required("entry_id"): str,
        vol.Required("batch_id"): str,
    }
)
@websocket_api.async_response
async def ws_undo_batch(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Undo a multi-item purchase batch in one click (all household users)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    records = entry.runtime_data.store.data.get("csv_imports", [])
    if any(r.get("id") == msg["batch_id"] for r in records):
        # CSV imports are removed only through the admin-only csv_undo command.
        connection.send_error(
            msg["id"], "csv_import_batch", "CSV imports can only be undone by an administrator."
        )
        return
    removed = await entry.runtime_data.coordinator.async_undo_batch(msg["batch_id"])
    connection.send_result(msg["id"], {"removed_count": removed})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/update_item",
        vol.Required("entry_id"): str,
        vol.Required("item_key"): str,
        vol.Optional("ignored"): bool,
        vol.Optional("custom_display_name"): vol.Any(str, None),
    }
)
@websocket_api.async_response
async def ws_update_item(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Update item settings such as ignored flag or custom display name (admin only).

    ``name_result`` tells what a new name means for the shopping list: see NameResult.
    """
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    updated = await entry.runtime_data.coordinator.async_update_item_settings(
        msg["item_key"],
        ignored=msg.get("ignored"),
        custom_display_name=msg.get("custom_display_name"),
    )
    name_result = updated.pop("name_result")
    connection.send_result(msg["id"], {"setting": updated, "name_result": name_result})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/merge_items",
        vol.Required("entry_id"): str,
        vol.Required("source_key"): str,
        vol.Required("target_key"): str,
    }
)
@websocket_api.async_response
async def ws_merge_items(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Merge source_key into target_key via alias map (admin only)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    try:
        await entry.runtime_data.coordinator.async_merge_items(msg["source_key"], msg["target_key"])
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_merge", str(err))
        return
    connection.send_result(msg["id"], {"merged": True})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/unmerge_alias",
        vol.Required("entry_id"): str,
        vol.Required("alias_key"): str,
    }
)
@websocket_api.async_response
async def ws_unmerge_alias(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Remove an alias mapping (admin only)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    removed = await entry.runtime_data.coordinator.async_unmerge_alias(msg["alias_key"])
    connection.send_result(msg["id"], {"removed": removed})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/set_name_link",
        vol.Required("entry_id"): str,
        vol.Required("name_key"): str,
        vol.Required("item_keys"): [str],
        vol.Optional("own", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_set_name_link(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Say which products a name on the list stands for (admin only).

    The answer replaces an earlier one: no products take it back, ``own`` marks a product of its
    own.
    """
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    try:
        target = await entry.runtime_data.coordinator.async_set_name_link(
            msg["name_key"], msg["item_keys"], own=msg["own"]
        )
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_link", str(err))
        return
    connection.send_result(msg["id"], {"item_key": target})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/export_data",
        vol.Required("entry_id"): str,
    }
)
@callback
def ws_export_data(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Export portable JSON backup of purchases, aliases, and item settings (admin only)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    connection.send_result(msg["id"], entry.runtime_data.store.export_data())


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/import_data",
        vol.Required("entry_id"): str,
        vol.Required("payload"): dict,
    }
)
@websocket_api.async_response
async def ws_import_data(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Validate and import JSON backup (admin only)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    try:
        counts = await entry.runtime_data.coordinator.async_import_backup(msg["payload"])
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_import", str(err))
        return
    connection.send_result(msg["id"], {"imported": counts})


_CSV_PAYLOAD_SCHEMA = {
    vol.Required("entry_id"): str,
    vol.Required("dates"): list,
    vol.Required("names"): list,
    vol.Optional("qtys", default=list): list,
    vol.Optional("filters", default=list): list,
    vol.Required("rows"): list,
    vol.Optional("date_format", default="auto"): str,
    vol.Optional("date_from"): vol.Any(str, None),
    vol.Optional("excluded", default=list): list,
    vol.Optional("filter_selected"): vol.Any(list, None),
    vol.Optional("filename", default=""): str,
}


@websocket_api.require_admin
@websocket_api.websocket_command(
    {vol.Required("type"): "shopping_radar/csv_preview", **_CSV_PAYLOAD_SCHEMA}
)
@websocket_api.async_response
async def ws_csv_preview(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Validate a compact CSV payload and return the preview (admin only, changes nothing)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    try:
        request = build_request(msg)
        preview = await entry.runtime_data.coordinator.async_csv_preview(request)
    except CsvImportError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], preview)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/csv_import",
        vol.Optional("mapping"): vol.Any(dict, None),
        **_CSV_PAYLOAD_SCHEMA,
    }
)
@websocket_api.async_response
async def ws_csv_import(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Append CSV purchases to this list (admin only; never replaces existing data)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    try:
        request = build_request(msg)
        result = await entry.runtime_data.coordinator.async_csv_import(
            request, msg.get("mapping")
        )
    except CsvImportError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], result)


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/csv_undo",
        vol.Required("entry_id"): str,
        vol.Required("import_id"): str,
    }
)
@websocket_api.async_response
async def ws_csv_undo(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Remove every purchase of one CSV import plus its import record (admin only)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    coordinator = entry.runtime_data.coordinator
    records = entry.runtime_data.store.data.get("csv_imports", [])
    known = any(r.get("id") == msg["import_id"] for r in records)
    if not known:
        connection.send_error(msg["id"], "unknown_import", "This CSV import no longer exists.")
        return
    removed = await coordinator.async_undo_batch(msg["import_id"])
    connection.send_result(msg["id"], {"removed_count": removed})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/update_options",
        vol.Required("entry_id"): str,
        vol.Optional(CONF_APPEND_SOURCE_TAG): bool,
        vol.Optional(CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE): bool,
        vol.Optional(CONF_AUTO_PUSH_ENABLED): bool,
        vol.Optional(CONF_AUTO_PUSH_SCOPE): vol.In(VALID_PUSH_SCOPES),
        vol.Optional(CONF_AUTO_PUSH_MIN_CONFIDENCE): vol.In(VALID_CONFIDENCE_TIERS),
        vol.Optional(CONF_MAX_DUE_SOON_DAYS): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=14)
        ),
        vol.Optional(CONF_MAX_MISSED_CYCLES): vol.All(
            vol.Coerce(float), vol.Range(min=1.5, max=10.0)
        ),
        vol.Optional(CONF_MAX_IQR_RATIO): vol.All(
            vol.Coerce(float), vol.Range(min=0.5, max=5.0)
        ),
        vol.Optional(CONF_QUANTITY_FACTOR_ENABLED): bool,
        vol.Optional(CONF_IGNORE_LONG_GAPS): bool,
        vol.Optional(CONF_AI_ENTITY_ID): vol.Any(str, None),
    }
)
@websocket_api.async_response
async def ws_update_options(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Update list & panel options live without reloading the config entry (admin only)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return

    option_keys = (
        CONF_APPEND_SOURCE_TAG,
        CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE,
        CONF_AUTO_PUSH_ENABLED,
        CONF_AUTO_PUSH_SCOPE,
        CONF_AUTO_PUSH_MIN_CONFIDENCE,
        CONF_MAX_DUE_SOON_DAYS,
        CONF_MAX_IQR_RATIO,
        CONF_MAX_MISSED_CYCLES,
        CONF_QUANTITY_FACTOR_ENABLED,
        CONF_IGNORE_LONG_GAPS,
        CONF_AI_ENTITY_ID,
    )
    updated = dict(entry.options)
    for k in option_keys:
        if k in msg:
            val = msg[k]
            if k == CONF_AI_ENTITY_ID:
                updated[k] = str(val or "").strip()
            else:
                updated[k] = val

    hass.config_entries.async_update_entry(entry, options=updated)
    connection.send_result(msg["id"], {"options": _serialize_entry_options(entry)})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/ai_suggest_merges",
        vol.Required("entry_id"): str,
        vol.Optional(CONF_AI_ENTITY_ID): vol.Any(str, None),
    }
)
@websocket_api.async_response
async def ws_ai_suggest_merges(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Run on-demand local-AI product recognition & merge suggestions (admin only)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return

    chosen_ai = str(
        msg.get(CONF_AI_ENTITY_ID) or entry.options.get(CONF_AI_ENTITY_ID) or ""
    ).strip()
    if not chosen_ai:
        connection.send_error(
            msg["id"],
            "no_ai_entity",
            "Please select a linked Home Assistant AI entity first.",
        )
        return

    if chosen_ai != str(entry.options.get(CONF_AI_ENTITY_ID) or ""):
        updated = dict(entry.options)
        updated[CONF_AI_ENTITY_ID] = chosen_ai
        hass.config_entries.async_update_entry(entry, options=updated)

    # The scan runs in the background: a small local model needs minutes, and the
    # outcome must survive a dropped connection. The panel reads it from get_state.
    snap = entry.runtime_data.coordinator.data
    runner = entry.runtime_data.ai_scan
    runner.async_start(
        ai_entity_id=chosen_ai,
        forecasts=list(snap.forecasts),
        language=hass.config.language or "de",
    )
    connection.send_result(msg["id"], {"job": runner.serialize(snap.forecasts)})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/ai_dismiss",
        vol.Required("entry_id"): str,
        vol.Required("source_key"): str,
        vol.Required("target_key"): str,
    }
)
@callback
def ws_ai_dismiss(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Hide one AI suggestion, also in later scans (admin only)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    entry.runtime_data.ai_scan.async_dismiss(msg["source_key"], msg["target_key"])
    connection.send_result(msg["id"], {})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): "shopping_radar/ai_reset_dismissed",
        vol.Required("entry_id"): str,
    }
)
@callback
def ws_ai_reset_dismissed(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Show the AI suggestions again that were turned down (admin only)."""
    entry = _resolve_target_entry(hass, connection, msg["id"], msg["entry_id"])
    if entry is None:
        return
    entry.runtime_data.ai_scan.async_reset_dismissed()
    connection.send_result(msg["id"], {})
