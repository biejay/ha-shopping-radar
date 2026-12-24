"""Persistent storage with version migration and validated JSON export/import."""

from __future__ import annotations

import logging
import uuid
from copy import deepcopy
from datetime import UTC, date, datetime
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store

from .const import DOMAIN, STORAGE_MINOR_VERSION, STORAGE_VERSION
from .csv_import import MAX_MAPPINGS, sanitize_import_records
from .name_links import connect_custom_names

_LOGGER = logging.getLogger(__name__)

MAX_IMPORT_PURCHASES = 50_000
MAX_STRING_LEN = 250
MAX_EVENT_LOG = 50
MAX_AI_DISMISSED = 1000


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(UTC).isoformat()


def _empty_store_data() -> dict[str, Any]:
    return {
        "baseline_seeded_at": None,
        "last_sync_at": None,
        "seen_completed_ever": False,
        "vanished_without_completed_count": 0,
        "last_auto_push_date": None,
        "list_snapshot": {},
        "purchases": [],
        "aliases": {},
        "item_settings": {},
        "auto_push_state": {},
        "events": [],
        "csv_imports": [],
        "csv_mappings": {},
        # Answers to "New on your list: ... Is this ...?" by name key (see name_links.py)
        "name_links": {},
        # AI suggestions the user has turned down, as [source key, target key]
        "ai_dismissed": [],
    }


def _connect_given_names(data: dict[str, Any]) -> None:
    """Names given to products before v0.6.0 did not count for them on the shopping list."""
    connected = connect_custom_names(data)
    if connected:
        _LOGGER.info("Connected %d product names with entries on the shopping list", connected)


class _MigratingStore(Store[dict[str, Any]]):
    """Home Assistant Store subclass supporting minor/major schema migrations."""

    async def _async_migrate_func(
        self,
        old_major_version: int,
        old_minor_version: int,
        old_data: dict[str, Any],
    ) -> dict[str, Any]:
        if old_major_version == 1:
            merged = _empty_store_data()
            if isinstance(old_data, dict):
                merged.update(old_data)
            if old_minor_version < 2:
                _connect_given_names(merged)
            return merged
        raise ValueError(f"Unsupported storage major version: {old_major_version}")


def validate_import_payload(payload: Any) -> dict[str, Any]:
    """Validate and sanitize a user-supplied JSON import dictionary."""
    if not isinstance(payload, dict):
        raise ValueError("Import payload must be a JSON object.")

    raw_purchases = payload.get("purchases")
    if not isinstance(raw_purchases, list):
        raise ValueError("Missing or invalid 'purchases' list in import payload.")
    if len(raw_purchases) > MAX_IMPORT_PURCHASES:
        raise ValueError(f"Too many purchases (max {MAX_IMPORT_PURCHASES}).")

    clean_purchases: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_purchases):
        if not isinstance(item, dict):
            raise ValueError(f"Purchase at index {idx} is not an object.")
        datum = str(item.get("datum") or "").strip()[:10]
        try:
            date.fromisoformat(datum)
        except ValueError as err:
            raise ValueError(f"Invalid ISO date '{datum}' at purchase index {idx}.") from err

        raw_summary = str(item.get("raw_summary") or "").strip()
        if not raw_summary or len(raw_summary) > MAX_STRING_LEN:
            raise ValueError(f"Invalid 'raw_summary' at purchase index {idx}.")

        raw_desc = item.get("raw_description")
        if raw_desc is not None:
            raw_desc = str(raw_desc).strip()[:MAX_STRING_LEN] or None

        qty_raw = item.get("quantity", 1.0)
        try:
            qty = round(float(qty_raw), 2) if qty_raw is not None else 1.0
        except (TypeError, ValueError) as err:
            raise ValueError(f"Invalid 'quantity' at purchase index {idx}.") from err
        if not (0.1 <= qty <= 999.0):
            raise ValueError(f"Quantity out of range (0.1..999) at purchase index {idx}.")

        recorded_at = str(item.get("recorded_at") or utc_now_iso()).strip()[:40]
        pid = str(item.get("id") or uuid.uuid4().hex[:12]).strip()[:36]
        ha_uid = item.get("ha_uid")
        if ha_uid is not None:
            ha_uid = str(ha_uid).strip()[:MAX_STRING_LEN] or None
        batch_id = item.get("batch_id")
        if batch_id is not None:
            batch_id = str(batch_id).strip()[:36] or None
        source = item.get("source") if item.get("source") in ("manual", "csv") else "auto"

        clean_purchases.append(
            {
                "id": pid,
                "datum": datum,
                "recorded_at": recorded_at,
                "raw_summary": raw_summary,
                "raw_description": raw_desc,
                "quantity": qty,
                "ha_uid": ha_uid,
                "batch_id": batch_id,
                "source": source,
                "status": "active",
            }
        )

    clean_aliases: dict[str, str] = {}
    raw_aliases = payload.get("aliases", {})
    if not isinstance(raw_aliases, dict):
        raise ValueError("'aliases' must be an object.")
    for src, dst in raw_aliases.items():
        s_key = str(src).strip()[:MAX_STRING_LEN]
        d_key = str(dst).strip()[:MAX_STRING_LEN]
        if s_key and d_key and s_key != d_key:
            clean_aliases[s_key] = d_key

    clean_settings: dict[str, dict[str, Any]] = {}
    raw_settings = payload.get("item_settings", {})
    if not isinstance(raw_settings, dict):
        raise ValueError("'item_settings' must be an object.")
    for k, val in raw_settings.items():
        key = str(k).strip()[:MAX_STRING_LEN]
        if not key or not isinstance(val, dict):
            continue
        custom_name = val.get("custom_display_name")
        if custom_name is not None:
            custom_name = str(custom_name).strip()[:MAX_STRING_LEN] or None
        snoozed_until = val.get("snoozed_until")
        if snoozed_until is not None:
            s_str = str(snoozed_until).strip()[:10]
            try:
                date.fromisoformat(s_str)
                snoozed_until = s_str
            except ValueError:
                snoozed_until = None
        clean_settings[key] = {
            "ignored": bool(val.get("ignored", False)),
            "custom_display_name": custom_name,
            "snoozed_until": snoozed_until,
        }
        if isinstance(val.get("name_key"), str) and val["name_key"] in clean_aliases:
            clean_settings[key]["name_key"] = val["name_key"]

    clean_links: dict[str, dict[str, Any]] = {}
    raw_links = payload.get("name_links")
    for k, val in raw_links.items() if isinstance(raw_links, dict) else ():
        key = str(k).strip()[:MAX_STRING_LEN]
        if not key or not isinstance(val, dict):
            continue
        joined = val.get("joined")
        given = val.get("given")
        clean_links[key] = {
            "name": str(val.get("name") or key).strip()[:MAX_STRING_LEN],
            "joined": [str(x)[:MAX_STRING_LEN] for x in joined] if isinstance(joined, list) else [],
            "given": str(given)[:MAX_STRING_LEN] if given else None,
            "at": str(val.get("at") or utc_now_iso())[:40],
        }

    raw_dismissed = payload.get("ai_dismissed")
    clean_dismissed = [
        [str(pair[0])[:MAX_STRING_LEN], str(pair[1])[:MAX_STRING_LEN]]
        for pair in (raw_dismissed if isinstance(raw_dismissed, list) else [])
        if isinstance(pair, list) and len(pair) == 2
    ]

    return {
        "purchases": clean_purchases,
        "aliases": clean_aliases,
        "item_settings": clean_settings,
        "csv_imports": sanitize_import_records(payload.get("csv_imports")),
        "name_links": clean_links,
        "ai_dismissed": clean_dismissed[-MAX_AI_DISMISSED:],
    }


class ShoppingRadarStore:
    """Wrapper around Home Assistant Store for runtime learning data."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store = _MigratingStore(
            hass,
            STORAGE_VERSION,
            f"{DOMAIN}.{entry_id}",
            minor_version=STORAGE_MINOR_VERSION,
        )
        self.data: dict[str, Any] = _empty_store_data()
        self.revision: int = 0

    async def async_load(self) -> None:
        """Load persisted data or initialize empty structure."""
        loaded = await self._store.async_load()
        base = _empty_store_data()
        if isinstance(loaded, dict):
            base.update(loaded)
        self.data = base

    @callback
    def async_schedule_save(self, delay: float = 2.0) -> None:
        """Schedule a debounced non-blocking save."""
        self.revision += 1
        self._store.async_delay_save(self._data_for_save, delay)

    async def async_flush(self) -> None:
        """Immediately persist current data to disk (used on unload/shutdown)."""
        await self._store.async_save(self._data_for_save())

    async def async_remove(self) -> None:
        """Delete the backing storage file when the config entry is removed."""
        await self._store.async_remove()

    @callback
    def _data_for_save(self) -> dict[str, Any]:
        return self.data

    def append_event(self, kind: str, message: str, count: int | None = None) -> None:
        """Record a recent operational notice in the capped ring buffer."""
        events: list[dict[str, Any]] = self.data.setdefault("events", [])
        events.append(
            {
                "ts": utc_now_iso(),
                "kind": kind,
                "message": message[:MAX_STRING_LEN],
                "count": count,
            }
        )
        if len(events) > MAX_EVENT_LOG:
            del events[:-MAX_EVENT_LOG]

    def remember_csv_mapping(self, mapping: dict[str, Any]) -> None:
        """Store a column mapping under its header key (newest MAX_MAPPINGS kept)."""
        mappings: dict[str, dict[str, Any]] = self.data.setdefault("csv_mappings", {})
        entry = {k: v for k, v in mapping.items() if k != "key"}
        entry["updated_at"] = utc_now_iso()
        mappings[mapping["key"]] = entry
        if len(mappings) > MAX_MAPPINGS:
            oldest = sorted(mappings, key=lambda k: str(mappings[k].get("updated_at", "")))
            for k in oldest[: len(mappings) - MAX_MAPPINGS]:
                del mappings[k]

    def export_data(self) -> dict[str, Any]:
        """Export portable user learning data (purchases, merges, names and settings)."""
        return {
            "schema_version": f"{STORAGE_VERSION}.{STORAGE_MINOR_VERSION}",
            "exported_at": utc_now_iso(),
            "purchases": deepcopy(self.data.get("purchases", [])),
            "aliases": deepcopy(self.data.get("aliases", {})),
            "item_settings": deepcopy(self.data.get("item_settings", {})),
            "csv_imports": deepcopy(self.data.get("csv_imports", [])),
            "name_links": deepcopy(self.data.get("name_links", {})),
            "ai_dismissed": deepcopy(self.data.get("ai_dismissed", [])),
        }

    def import_data(self, payload: Any) -> dict[str, int]:
        """Validate and import user learning data, replacing purchases/aliases/settings."""
        validated = validate_import_payload(payload)
        self.data["purchases"] = validated["purchases"]
        self.data["aliases"] = validated["aliases"]
        self.data["item_settings"] = validated["item_settings"]
        self.data["name_links"] = validated["name_links"]
        self.data["ai_dismissed"] = validated["ai_dismissed"]
        if "name_links" not in payload:  # backup made before v0.6.0
            _connect_given_names(self.data)
        # Keep only import records whose purchases actually came along (undo needs them).
        batch_ids = {p["batch_id"] for p in validated["purchases"] if p["batch_id"]}
        self.data["csv_imports"] = [r for r in validated["csv_imports"] if r["id"] in batch_ids]
        self.append_event(
            "import",
            f"JSON-Import übernommen ({len(validated['purchases'])} Käufe).",
            count=len(validated["purchases"]),
        )
        self.async_schedule_save(delay=0.5)
        return {
            "purchases": len(validated["purchases"]),
            "aliases": len(validated["aliases"]),
            "item_settings": len(validated["item_settings"]),
        }
