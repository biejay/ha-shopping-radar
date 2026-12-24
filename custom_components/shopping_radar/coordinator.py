"""Coordinator managing to-do list events, snapshot transitions, undo, forecasts, and auto-push."""

from __future__ import annotations

import asyncio
import copy
import logging
import time
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_track_entity_registry_updated_event,
    async_track_state_change_event,
    async_track_state_report_event,
    async_track_time_change,
)
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    BULK_UNKNOWN_COMPLETED_MIN_COUNT,
    BULK_UNKNOWN_COMPLETED_MIN_RATIO,
    CONF_APPEND_SOURCE_TAG,
    CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE,
    CONF_ENTITY_REGISTRY_ID,
    CONF_TODO_ENTITY_ID,
    CONFIDENCE_RANK,
    DEFAULT_APPEND_SOURCE_TAG,
    DEFAULT_DISAPPEARANCE_COUNTS_AS_PURCHASE,
    DOMAIN,
    SIGNAL_UPDATED,
    SNAPSHOT_RETENTION_DAYS,
    SOURCE_SUFFIX_DE,
    SOURCE_SUFFIX_EN,
    UNDO_WINDOW_SECONDS,
)
from .csv_import import (
    MAX_IMPORT_RECORDS,
    CsvAnalysis,
    CsvContext,
    CsvImportError,
    CsvRequest,
    analyze,
    sanitize_mapping,
    serialize_preview,
)
from .forecast import ForecastOptions, ItemForecast, compute_forecasts
from .matching import index_open_items, normalize_and_extract, resolve_canonical_key
from .name_links import (
    find_name_questions,
    separate_alias,
    set_custom_name,
    set_name_link,
    undo_name_link,
)
from .store import MAX_IMPORT_PURCHASES, ShoppingRadarStore

_LOGGER = logging.getLogger(__name__)


def is_push_candidate(fc: ItemForecast, *, scope: str, min_confidence: str) -> bool:
    """Whether the daily auto-push would put this forecast on the list (ignoring the open list)."""
    # Only what the panel suggests: never after two purchases (cold start), and nothing
    # that was left out on several shopping trips.
    if not fc.suggested:
        return False
    min_rank = CONFIDENCE_RANK.get(min_confidence, CONFIDENCE_RANK["medium"])
    if CONFIDENCE_RANK.get(fc.confidence, 0) < min_rank:
        return False
    if fc.in_cooldown:
        return False
    if scope == "overdue":
        return fc.status == "overdue"
    if scope == "overdue_and_due_soon":
        return fc.status in {"overdue", "due_soon"}
    # due_or_overdue
    return (
        fc.status in {"overdue", "due_soon"}
        and fc.days_until_due is not None
        and fc.days_until_due <= 0
    )


def open_list_match(
    fc: ItemForecast, open_index: dict[str, str], aliases: dict[str, str]
) -> str | None:
    """Entry on the open list that stands for this product, by its key or the name it was given."""
    found = open_index.get(fc.item_key)
    if found is None and fc.display_name not in fc.raw_variants:
        # Two products may carry the same given name; the entry covers both of them.
        named = normalize_and_extract(fc.display_name).canonical_key
        found = open_index.get(resolve_canonical_key(named, aliases))
    return found


@dataclass
class CoordinatorSnapshot:
    """Computed state exposed to sensors and WebSocket clients."""

    entry_id: str
    title: str
    todo_entity_id: str
    entity_available: bool
    open_items_count: int
    open_items: list[dict[str, str | None]]
    forecasts: list[ItemForecast]
    suggestions: list[ItemForecast]  # what to buy next, best first, without the open list
    overdue_count: int
    due_soon_count: int
    ok_count: int
    learning_count: int
    tracked_count: int
    show_todoist_hint: bool
    revision: int  # of the stored data this was computed from


def apply_snapshot_transition(
    store_data: dict[str, Any],
    current_items: list[dict[str, str | None]],
    *,
    disappearance_counts_as_purchase: bool,
    today: date,
    now_utc: datetime,
) -> dict[str, Any]:
    """
    Pure, deterministic state machine processing a freshly fetched todo list snapshot.

    Mutates store_data['list_snapshot'], store_data['purchases'], etc. in place and
    returns a summary dict describing recorded purchases, undone purchases, or resyncs.
    """
    now_iso = now_utc.isoformat()
    today_iso = today.isoformat()
    prev_snapshot: dict[str, dict[str, Any]] = store_data.setdefault("list_snapshot", {})
    purchases: list[dict[str, Any]] = store_data.setdefault("purchases", [])
    aliases: dict[str, str] = store_data.setdefault("aliases", {})
    auto_push_state: dict[str, dict[str, Any]] = store_data.setdefault("auto_push_state", {})

    changed = False
    if any(it.get("status") == "completed" for it in current_items) and not store_data.get(
        "seen_completed_ever"
    ):
        store_data["seen_completed_ever"] = True
        changed = True

    # 1. Initial baseline seeding on first successful read (0 fake historical purchases!)
    if not store_data.get("baseline_seeded_at"):
        new_snap: dict[str, dict[str, Any]] = {}
        for it in current_items:
            uid = str(it.get("uid") or "").strip()
            summary = str(it.get("summary") or "").strip()
            if not uid or not summary:
                continue
            new_snap[uid] = {
                "summary": summary,
                "description": it.get("description"),
                "status": "completed" if it.get("status") == "completed" else "needs_action",
                "missing_since": None,
            }
        store_data["list_snapshot"] = new_snap
        store_data["baseline_seeded_at"] = now_iso
        store_data["last_sync_at"] = now_iso
        return {
            "changed": True,
            "baseline_seeded": True,
            "bulk_resync_skipped": 0,
            "recorded": [],
            "undone": [],
        }

    curr_by_uid: dict[str, dict[str, str | None]] = {}
    for it in current_items:
        uid = str(it.get("uid") or "").strip()
        summary = str(it.get("summary") or "").strip()
        if not uid or not summary:
            continue
        curr_by_uid[uid] = {
            "uid": uid,
            "summary": summary,
            "description": it.get("description"),
            "status": "completed" if it.get("status") == "completed" else "needs_action",
        }

    # 2. Differentiated Bulk-Guard: ONLY for previously unknown UIDs appearing directly as completed
    unknown_completed_uids = [
        uid
        for uid, it in curr_by_uid.items()
        if uid not in prev_snapshot and it["status"] == "completed"
    ]
    total_curr = max(1, len(curr_by_uid))
    bulk_unknown_guard = (
        len(unknown_completed_uids) > BULK_UNKNOWN_COMPLETED_MIN_COUNT
        and (len(unknown_completed_uids) / total_curr) > BULK_UNKNOWN_COMPLETED_MIN_RATIO
    )

    candidate_purchases: list[dict[str, Any]] = []
    undone_purchases: list[dict[str, Any]] = []

    def _try_undo_recent_purchase(uid: str) -> bool:
        """Revert the latest purchase for uid if recorded within the 10-minute undo window."""
        for idx in range(len(purchases) - 1, -1, -1):
            p = purchases[idx]
            if p.get("ha_uid") == uid and p.get("status", "active") == "active":
                rec_raw = p.get("recorded_at")
                if rec_raw:
                    try:
                        rec_dt = datetime.fromisoformat(str(rec_raw))
                        if rec_dt.tzinfo is None:
                            rec_dt = rec_dt.replace(tzinfo=UTC)
                        if 0 <= (now_utc - rec_dt).total_seconds() <= UNDO_WINDOW_SECONDS:
                            removed = purchases.pop(idx)
                            undone_purchases.append(removed)
                            return True
                    except ValueError:
                        pass
                break
        return False

    # 3. Inspect current items against previous snapshot
    for uid, curr in curr_by_uid.items():
        prev = prev_snapshot.get(uid)
        curr_status = curr["status"]

        if curr_status == "needs_action":
            # Check 10-minute undo in BOTH modes:
            # - Standard mode: completed -> needs_action
            # - Todoist mode: vanished -> needs_action
            if prev is not None and prev.get("status") in {"completed", "vanished"}:
                if _try_undo_recent_purchase(uid):
                    changed = True

            new_entry = {
                "summary": curr["summary"],
                "description": curr["description"],
                "status": "needs_action",
                "missing_since": None,
            }
            if prev != new_entry:
                prev_snapshot[uid] = new_entry
                changed = True
            continue

        # curr_status == "completed"
        if prev is None:
            if not bulk_unknown_guard:
                parsed = normalize_and_extract(curr["summary"] or "", curr["description"])
                if parsed.canonical_key:
                    candidate_purchases.append(
                        {
                            "datum": today_iso,
                            "recorded_at": now_iso,
                            "raw_summary": curr["summary"],
                            "raw_description": curr["description"],
                            "quantity": parsed.quantity,
                            "ha_uid": uid,
                            "source": "auto",
                            "status": "active",
                        }
                    )
        elif prev.get("status") == "needs_action":
            # Known open item checked off -> ALWAYS a genuine purchase!
            parsed = normalize_and_extract(curr["summary"] or "", curr["description"])
            if parsed.canonical_key:
                candidate_purchases.append(
                    {
                        "datum": today_iso,
                        "recorded_at": now_iso,
                        "raw_summary": curr["summary"],
                        "raw_description": curr["description"],
                        "quantity": parsed.quantity,
                        "ha_uid": uid,
                        "source": "auto",
                        "status": "active",
                    }
                )

        new_entry = {
            "summary": curr["summary"],
            "description": curr["description"],
            "status": "completed",
            "missing_since": None,
        }
        if prev != new_entry:
            prev_snapshot[uid] = new_entry
            changed = True

    # 4. Inspect items that disappeared from current_items
    for uid, prev in list(prev_snapshot.items()):
        if uid in curr_by_uid:
            continue

        prev_status = prev.get("status")
        if prev_status == "needs_action":
            summary = str(prev.get("summary") or "").strip()
            description = prev.get("description")
            if disappearance_counts_as_purchase and summary:
                parsed = normalize_and_extract(summary, description)
                if parsed.canonical_key:
                    candidate_purchases.append(
                        {
                            "datum": today_iso,
                            "recorded_at": now_iso,
                            "raw_summary": summary,
                            "raw_description": description,
                            "quantity": parsed.quantity,
                            "ha_uid": uid,
                            "source": "auto",
                            "status": "active",
                        }
                    )
            else:
                store_data["vanished_without_completed_count"] = (
                    int(store_data.get("vanished_without_completed_count", 0)) + 1
                )
                # Standard mode: if an auto-pushed item was deleted without completion,
                # refresh its cooldown timestamp as a "not needed right now" signal (§3.2.4).
                if summary:
                    parsed = normalize_and_extract(summary, description)
                    canon = resolve_canonical_key(parsed.canonical_key, aliases)
                    if canon in auto_push_state:
                        auto_push_state[canon]["last_pushed_at"] = now_iso

            prev["status"] = "vanished"
            prev["missing_since"] = now_iso
            changed = True
        elif prev_status == "completed":
            prev["status"] = "vanished"
            prev["missing_since"] = prev.get("missing_since") or now_iso
            changed = True

        # 5. Snapshot hygiene: prune vanished UIDs older than 30 days
        missing_since_raw = prev.get("missing_since")
        if missing_since_raw:
            try:
                miss_dt = datetime.fromisoformat(str(missing_since_raw))
                if miss_dt.tzinfo is None:
                    miss_dt = miss_dt.replace(tzinfo=UTC)
                if (now_utc - miss_dt).days >= SNAPSHOT_RETENTION_DAYS:
                    del prev_snapshot[uid]
                    changed = True
            except ValueError:
                del prev_snapshot[uid]
                changed = True

    # 6. Assign shared batch_id if >= 2 purchases occurred in the same sync cycle
    batch_id = uuid.uuid4().hex[:10] if len(candidate_purchases) >= 2 else None
    recorded: list[dict[str, Any]] = []
    for cand in candidate_purchases:
        entry = {
            "id": uuid.uuid4().hex[:12],
            **cand,
            "batch_id": batch_id,
        }
        purchases.append(entry)
        recorded.append(entry)
        changed = True

    store_data["last_sync_at"] = now_iso
    return {
        "changed": changed,
        "baseline_seeded": False,
        "bulk_resync_skipped": len(unknown_completed_uids) if bulk_unknown_guard else 0,
        "batch_id": batch_id,
        "recorded": recorded,
        "undone": undone_purchases,
    }


class ShoppingRadarCoordinator(DataUpdateCoordinator[CoordinatorSnapshot]):
    """Per-entry coordinator managing live to-do tracking, forecasts, and auto-push."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        store: ShoppingRadarStore,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(minutes=5),
            config_entry=entry,
        )
        self.entry = entry
        self.store = store
        self._lock = asyncio.Lock()
        self._unsubs: list[CALLBACK_TYPE] = []
        self._current_entity_id: str = self._resolve_todo_entity_id()
        self._last_open_items: list[dict[str, str | None]] = []
        self._entity_available: bool = True
        self._fetching_items: bool = False
        self._last_read: tuple[float, float] = (0.0, 0.0)  # start and end, UNIX time
        self._refresh_again: bool = False
        self._last_published: tuple[Any, ...] | None = None
        self._name_questions: tuple[tuple[Any, ...], list[dict[str, Any]]] | None = None

    def _resolve_todo_entity_id(self) -> str:
        """Resolve the current entity_id via Entity Registry UUID if available."""
        reg_id = self.entry.data.get(CONF_ENTITY_REGISTRY_ID)
        if reg_id:
            ent_reg = er.async_get(self.hass)
            reg_entry = ent_reg.async_get(reg_id)
            if reg_entry is not None:
                return reg_entry.entity_id
        return str(self.entry.data[CONF_TODO_ENTITY_ID])

    @property
    def todo_entity_id(self) -> str:
        """Return currently resolved target todo entity ID."""
        return self._current_entity_id

    @property
    def disappearance_counts_as_purchase(self) -> bool:
        """Return whether vanishing open items count as purchases (Todoist mode)."""
        return bool(
            self.entry.options.get(
                CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE,
                DEFAULT_DISAPPEARANCE_COUNTS_AS_PURCHASE,
            )
        )

    @property
    def append_source_tag(self) -> bool:
        """Return whether items added to todo.* should carry the 'von Shopping Radar' suffix."""
        return bool(self.entry.options.get(CONF_APPEND_SOURCE_TAG, DEFAULT_APPEND_SOURCE_TAG))

    def _format_outgoing_todo_item(self, display_name: str, quantity: int | None = None) -> str:
        """Format outgoing item summary with optional quantity and 'von Shopping Radar' tag."""
        item_text = (
            f"{quantity}x {display_name}"
            if quantity is not None and quantity > 1
            else display_name
        )
        if self.append_source_tag:
            lang = (self.hass.config.language or "en").lower()
            suffix = SOURCE_SUFFIX_DE if lang.startswith("de") else SOURCE_SUFFIX_EN
            if not item_text.lower().endswith(suffix.strip().lower()):
                item_text = f"{item_text}{suffix}"
        return item_text

    @property
    def forecast_options(self) -> ForecastOptions:
        """Return resolved ForecastOptions from entry.options."""
        return ForecastOptions.from_mapping(dict(self.entry.options))

    def async_setup_listeners(self) -> None:
        """Subscribe to state, entity registry, and midnight events."""
        self._current_entity_id = self._resolve_todo_entity_id()
        if self.hass.states.get(self._current_entity_id) is not None or er.async_get(
            self.hass
        ).async_get(self._current_entity_id):
            ir.async_delete_issue(
                self.hass, DOMAIN, f"todo_entity_removed_{self.entry.entry_id}"
            )
        tracked_ids = [self._current_entity_id]

        self._unsubs.append(
            async_track_state_change_event(self.hass, tracked_ids, self._handle_todo_change)
        )
        self._unsubs.append(
            async_track_state_report_event(self.hass, tracked_ids, self._handle_todo_report)
        )
        self._unsubs.append(
            async_track_entity_registry_updated_event(
                self.hass, tracked_ids, self._handle_registry_event
            )
        )
        self._unsubs.append(
            async_track_time_change(self.hass, self._handle_midnight, hour=0, minute=0, second=5)
        )

    @callback
    def async_remove_listeners(self) -> None:
        """Unsubscribe all event and timer callbacks."""
        while self._unsubs:
            unsub = self._unsubs.pop()
            unsub()

    @callback
    def _handle_todo_change(self, _event: Event[Any]) -> None:
        """Real state change (open-item count changed): never drop it.

        If a read is in flight, the change may not be contained in its response,
        so a follow-up refresh is queued and runs once the current one finishes.
        """
        if self._fetching_items:
            self._refresh_again = True
            return
        self._queue_todo_refresh()

    @callback
    def _handle_todo_report(self, event: Event[Any]) -> None:
        """Same-state report (cloud poll or our own todo.get_items call).

        Reports fired while our own read is in flight are self-induced (entity
        services write the polled state back) and are ignored to avoid a refresh loop.
        Home Assistant queues events fired while it handles another one, so such a report
        may arrive when the read is over: the time it was fired decides.
        """
        started, ended = self._last_read
        if self._fetching_items or started <= event.time_fired_timestamp <= ended:
            return
        self._queue_todo_refresh()

    @callback
    def _queue_todo_refresh(self) -> None:
        """Start an out-of-band refresh triggered by a to-do event.

        Must NOT be named ``_schedule_refresh``: DataUpdateCoordinator calls that
        method after every refresh to arm the next ``update_interval`` timer.
        Overriding it turned each refresh into an immediate follow-up refresh,
        i.e. an endless ``todo.get_items`` loop that pinned the event loop.
        """
        self.entry.async_create_background_task(
            self.hass, self.async_refresh(), f"{DOMAIN}_refresh_{self.entry.entry_id}"
        )

    @callback
    def _handle_registry_event(self, event: Event[Any]) -> None:
        """Reload entry cleanly when the watched todo entity is renamed in the Entity Registry."""
        data = event.data
        if data.get("action") == "remove":
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                f"todo_entity_removed_{self.entry.entry_id}",
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="todo_entity_removed",
                translation_placeholders={
                    "entity_id": self._current_entity_id,
                    "title": self.entry.title,
                },
            )
            return
        if data.get("action") == "update" and "entity_id" in data.get("changes", {}):
            _LOGGER.info(
                "Detected entity rename for %s -> scheduling config entry reload",
                self._current_entity_id,
            )
            self.hass.config_entries.async_schedule_reload(self.entry.entry_id)

    @callback
    def _handle_midnight(self, _now: datetime) -> None:
        """Recompute forecasts and trigger daily auto-push at local midnight."""
        self.entry.async_create_background_task(
            self.hass,
            self.async_recompute_only(check_daily_auto_push=True),
            f"{DOMAIN}_midnight_{self.entry.entry_id}",
        )

    async def async_handle_options_updated(self) -> None:
        """Apply updated entry.options live without reloading the ConfigEntry."""
        await self.async_recompute_only(check_daily_auto_push=True)

    async def _async_fetch_todo_items_raw(
        self,
    ) -> tuple[bool, list[dict[str, str | None]]]:
        """
        Fetch all items from target todo.* entity with availability & consistency checks.

        Returns (is_valid, items). Never raises on transient entity errors.
        """
        entity_id = self._resolve_todo_entity_id()
        self._current_entity_id = entity_id

        state = self.hass.states.get(entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return False, []

        if not self.hass.services.has_service("todo", "get_items"):
            return False, []

        self._fetching_items = True
        started = time.time()
        try:
            resp = await self.hass.services.async_call(
                "todo",
                "get_items",
                {"entity_id": entity_id},
                blocking=True,
                return_response=True,
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Failed reading todo items from %s: %s", entity_id, err)
            return False, []
        finally:
            self._fetching_items = False
            self._last_read = (started, time.time())

        if not isinstance(resp, dict):
            return False, []

        entity_payload = resp.get(entity_id)
        if not isinstance(entity_payload, dict):
            return False, []
        raw_items = entity_payload.get("items")
        if not isinstance(raw_items, list):
            return False, []

        parsed_items: list[dict[str, str | None]] = []
        open_count = 0
        for raw in raw_items:
            if not isinstance(raw, dict):
                continue
            summary = str(raw.get("summary") or "").strip()
            if not summary:
                continue
            uid = str(raw.get("uid") or f"summary:{summary.lower()}").strip()
            status = "completed" if raw.get("status") == "completed" else "needs_action"
            if status == "needs_action":
                open_count += 1
            desc = raw.get("description")
            parsed_items.append(
                {
                    "uid": uid,
                    "summary": summary,
                    "description": str(desc).strip() if desc else None,
                    "status": status,
                }
            )

        # Consistency guard (§3.2.2): if state > 0 open items, empty open result is invalid
        try:
            expected_open = int(state.state)
            if expected_open > 0 and open_count == 0:
                _LOGGER.warning(
                    "Inconsistent todo.get_items response for %s (state=%s, open=0); skipping sync",
                    entity_id,
                    state.state,
                )
                return False, []
        except (TypeError, ValueError):
            pass

        return True, parsed_items

    def _build_snapshot_locked(self) -> CoordinatorSnapshot:
        """Compute forecasts and KPI counts from current store data (call inside lock)."""
        today = dt_util.now().date()
        now_utc = dt_util.utcnow()
        opts = self.forecast_options
        aliases = self.store.data.get("aliases", {})

        forecasts = compute_forecasts(
            purchases=self.store.data.get("purchases", []),
            aliases=aliases,
            item_settings=self.store.data.get("item_settings", {}),
            auto_push_state=self.store.data.get("auto_push_state", {}),
            options=opts,
            today=today,
            now_utc=now_utc,
        )

        open_index = index_open_items(self._last_open_items, aliases)
        for fc in forecasts:
            matched = open_list_match(fc, open_index, aliases)
            fc.on_open_list = matched is not None
            fc.open_list_match = matched

        suggestions = sorted(
            (f for f in forecasts if f.suggested and not f.on_open_list),
            key=lambda f: f.suggestion_rank or 0,
        )
        overdue_count = sum(1 for f in suggestions if f.status == "overdue")
        due_soon_count = sum(1 for f in suggestions if f.status == "due_soon")
        ok_count = sum(1 for f in forecasts if f.status == "ok")
        learning_count = sum(1 for f in forecasts if f.status == "learning")
        tracked_count = sum(1 for f in forecasts if f.status not in {"ignored", "one_off"})

        show_todoist_hint = (
            bool(self.store.data.get("baseline_seeded_at"))
            and not self.disappearance_counts_as_purchase
            and not bool(self.store.data.get("seen_completed_ever"))
            and int(self.store.data.get("vanished_without_completed_count", 0)) >= 2
        )

        return CoordinatorSnapshot(
            entry_id=self.entry.entry_id,
            title=self.entry.title,
            todo_entity_id=self._current_entity_id,
            entity_available=self._entity_available,
            open_items_count=len(self._last_open_items),
            open_items=list(self._last_open_items),
            forecasts=forecasts,
            suggestions=suggestions,
            overdue_count=overdue_count,
            due_soon_count=due_soon_count,
            ok_count=ok_count,
            learning_count=learning_count,
            tracked_count=tracked_count,
            show_todoist_hint=show_todoist_hint,
            revision=self.store.revision,
        )

    async def _async_update_data(self) -> CoordinatorSnapshot:
        """Fetch current todo items, detect transitions, save if changed, and notify subscribers."""
        async with self._lock:
            self._refresh_again = False
            valid, all_items = await self._async_fetch_todo_items_raw()
            self._entity_available = valid

            if valid:
                self._last_open_items = [
                    {"summary": it["summary"], "description": it["description"]}
                    for it in all_items
                    if it["status"] == "needs_action"
                ]
                today = dt_util.now().date()
                now_utc = dt_util.utcnow()
                transition = apply_snapshot_transition(
                    self.store.data,
                    all_items,
                    disappearance_counts_as_purchase=self.disappearance_counts_as_purchase,
                    today=today,
                    now_utc=now_utc,
                )

                if transition["baseline_seeded"]:
                    self.store.append_event(
                        "baseline",
                        f"Start-Snapshot mit {len(all_items)} Einträgen angelegt.",
                        count=len(all_items),
                    )
                if transition["bulk_resync_skipped"] > 0:
                    _LOGGER.warning(
                        "Bulk unknown completed UIDs (%d) on %s treated as baseline resync",
                        transition["bulk_resync_skipped"],
                        self._current_entity_id,
                    )
                    skipped_cnt = transition["bulk_resync_skipped"]
                    self.store.append_event(
                        "bulk_guard",
                        f"{skipped_cnt} unbekannte erledigte Einträge als Baseline übernommen.",
                        count=skipped_cnt,
                    )
                if transition["recorded"]:
                    cnt = len(transition["recorded"])
                    self.store.append_event(
                        "purchase",
                        f"{cnt} Einkauf/Einkäufe automatisch erfasst.",
                        count=cnt,
                    )
                if transition["undone"]:
                    cnt = len(transition["undone"])
                    self.store.append_event(
                        "undo",
                        f"{cnt} kürzlich abgehakter Eintrag zurückgenommen (10-Min-Undo).",
                        count=cnt,
                    )

                # Daily auto-push check (runs at most once per calendar date when enabled)
                opts = self.forecast_options
                if (
                    opts.auto_push_enabled
                    and self.store.data.get("last_auto_push_date") != today.isoformat()
                ):
                    await self._async_run_auto_push_locked(
                        scope=opts.auto_push_scope,
                        min_confidence=opts.auto_push_min_confidence,
                        mark_daily_run=True,
                    )

                # Only write .storage when something persistent actually changed
                # (cloud lists report their state every 1-2 minutes).
                if transition["changed"]:
                    self.store.async_schedule_save()

            snapshot = self._build_snapshot_locked()
            refresh_again = self._refresh_again
            self._refresh_again = False

        published = (
            self.store.revision,
            snapshot.entity_available,
            tuple((it["summary"], it["description"]) for it in snapshot.open_items),
            dt_util.now().date().isoformat(),
        )
        if published != self._last_published:
            self._last_published = published
            async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)
        if refresh_again:
            self._queue_todo_refresh()
        return snapshot

    async def async_recompute_only(
        self, *, check_daily_auto_push: bool = False
    ) -> CoordinatorSnapshot:
        """Recompute forecasts without polling external todo list (unless daily auto-push fires)."""
        async with self._lock:
            today = dt_util.now().date()
            opts = self.forecast_options
            if (
                check_daily_auto_push
                and opts.auto_push_enabled
                and self.store.data.get("last_auto_push_date") != today.isoformat()
            ):
                await self._async_run_auto_push_locked(
                    scope=opts.auto_push_scope,
                    min_confidence=opts.auto_push_min_confidence,
                    mark_daily_run=True,
                )
            snapshot = self._build_snapshot_locked()

        self.async_set_updated_data(snapshot)
        async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)
        return snapshot

    async def _async_run_auto_push_locked(
        self,
        *,
        scope: str,
        min_confidence: str,
        mark_daily_run: bool,
    ) -> list[str]:
        """Push eligible due items onto todo.* list with fresh duplicate check under lock."""
        valid, all_items = await self._async_fetch_todo_items_raw()
        if not valid:
            return []

        fresh_open = [
            {"summary": it["summary"], "description": it["description"]}
            for it in all_items
            if it["status"] == "needs_action"
        ]
        self._last_open_items = fresh_open

        today = dt_util.now().date()
        now_utc = dt_util.utcnow()
        aliases = self.store.data.get("aliases", {})
        forecasts = compute_forecasts(
            purchases=self.store.data.get("purchases", []),
            aliases=aliases,
            item_settings=self.store.data.get("item_settings", {}),
            auto_push_state=self.store.data.get("auto_push_state", {}),
            options=self.forecast_options,
            today=today,
            now_utc=now_utc,
        )

        pushed_names: list[str] = []
        auto_push_state: dict[str, dict[str, Any]] = self.store.data.setdefault(
            "auto_push_state", {}
        )
        open_index = index_open_items(fresh_open, aliases)

        for fc in forecasts:
            if not is_push_candidate(fc, scope=scope, min_confidence=min_confidence):
                continue

            if open_list_match(fc, open_index, aliases) is not None:
                continue

            outgoing_text = self._format_outgoing_todo_item(fc.display_name)
            await self.hass.services.async_call(
                "todo",
                "add_item",
                {"entity_id": self._current_entity_id, "item": outgoing_text},
                blocking=True,
            )
            fresh_open.append({"summary": outgoing_text, "description": None})
            open_index = index_open_items(fresh_open, aliases) | {fc.item_key: outgoing_text}
            prev_push = auto_push_state.get(fc.item_key, {})
            auto_push_state[fc.item_key] = {
                "last_pushed_at": now_utc.isoformat(),
                "last_purchase_date": fc.last_purchase,
                "push_count": int(prev_push.get("push_count", 0)) + 1,
            }
            pushed_names.append(outgoing_text)

        if mark_daily_run:
            self.store.data["last_auto_push_date"] = today.isoformat()
        if pushed_names:
            self.store.append_event(
                "auto_push",
                f"{len(pushed_names)} Vorschläge auf die Einkaufsliste gesetzt.",
                count=len(pushed_names),
            )
        self.store.async_schedule_save()
        return pushed_names

    async def async_add_items_to_todo(
        self, item_keys: list[str], quantity: int | None = None
    ) -> dict[str, list[str]]:
        """Manually push one or more canonical item_keys onto the watched todo.* list."""
        async with self._lock:
            valid, all_items = await self._async_fetch_todo_items_raw()
            fresh_open = (
                [
                    {"summary": it["summary"], "description": it["description"]}
                    for it in all_items
                    if it["status"] == "needs_action"
                ]
                if valid
                else list(self._last_open_items)
            )
            aliases = self.store.data.get("aliases", {})
            snapshot = self._build_snapshot_locked()
            by_key = {f.item_key: f for f in snapshot.forecasts}
            open_index = index_open_items(fresh_open, aliases)

            added: list[str] = []
            skipped_existing: list[str] = []

            for raw_key in item_keys:
                resolved = resolve_canonical_key(raw_key.strip(), aliases)
                fc = by_key.get(resolved)
                if fc is None:
                    continue
                if open_list_match(fc, open_index, aliases) is not None:
                    skipped_existing.append(fc.display_name)
                    continue

                item_text = self._format_outgoing_todo_item(fc.display_name, quantity)
                await self.hass.services.async_call(
                    "todo",
                    "add_item",
                    {"entity_id": self._current_entity_id, "item": item_text},
                    blocking=True,
                )
                fresh_open.append({"summary": item_text, "description": None})
                open_index = index_open_items(fresh_open, aliases) | {fc.item_key: item_text}
                added.append(item_text)

            self._last_open_items = fresh_open
            new_snapshot = self._build_snapshot_locked()

        self.async_set_updated_data(new_snapshot)
        async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)
        return {"added": added, "skipped_existing": skipped_existing}

    async def async_push_due_items(self, *, scope: str, min_confidence: str) -> list[str]:
        """Service action handler pushing due items under lock."""
        async with self._lock:
            pushed = await self._async_run_auto_push_locked(
                scope=scope, min_confidence=min_confidence, mark_daily_run=False
            )
            new_snapshot = self._build_snapshot_locked()

        self.async_set_updated_data(new_snapshot)
        async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)
        return pushed

    async def async_snooze_item(self, item_key: str, days: int) -> str | None:
        """Snooze an item for N days (or clear snooze when days <= 0)."""
        async with self._lock:
            aliases = self.store.data.get("aliases", {})
            canon = resolve_canonical_key(item_key.strip(), aliases)
            settings_map = self.store.data.setdefault("item_settings", {})
            entry = settings_map.setdefault(
                canon, {"ignored": False, "custom_display_name": None, "snoozed_until": None}
            )
            if days <= 0:
                entry["snoozed_until"] = None
            else:
                until = dt_util.now().date() + timedelta(days=min(365, days))
                entry["snoozed_until"] = until.isoformat()
            self.store.async_schedule_save()
            new_snapshot = self._build_snapshot_locked()

        self.async_set_updated_data(new_snapshot)
        async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)
        return entry["snoozed_until"]

    async def async_record_manual_purchase(
        self,
        summary: str,
        purchase_date: date | None = None,
        quantity: float = 1.0,
    ) -> dict[str, Any]:
        """Manually record a purchase (e.g. off-list spontaneous buy)."""
        cleaned = summary.strip()
        if not cleaned:
            raise ValueError("Summary cannot be empty.")
        parsed = normalize_and_extract(cleaned)
        if not parsed.canonical_key:
            raise ValueError("Could not parse item summary.")

        eff_qty = round(max(0.1, float(quantity)), 2) if quantity != 1.0 else parsed.quantity
        today = dt_util.now().date()
        if purchase_date is not None and purchase_date > today:
            raise ValueError("Purchase date cannot be in the future.")
        target_date = (purchase_date or today).isoformat()

        async with self._lock:
            record = {
                "id": uuid.uuid4().hex[:12],
                "datum": target_date,
                "recorded_at": dt_util.utcnow().isoformat(),
                "raw_summary": cleaned,
                "raw_description": None,
                "quantity": eff_qty,
                "ha_uid": None,
                "batch_id": None,
                "source": "manual",
                "status": "active",
            }
            self.store.data.setdefault("purchases", []).append(record)
            self.store.async_schedule_save()
            new_snapshot = self._build_snapshot_locked()

        self.async_set_updated_data(new_snapshot)
        async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)
        return record

    async def async_delete_purchase(self, purchase_id: str) -> bool:
        """Delete a single recorded purchase by ID."""
        async with self._lock:
            purchases: list[dict[str, Any]] = self.store.data.get("purchases", [])
            before = len(purchases)
            self.store.data["purchases"] = [p for p in purchases if p.get("id") != purchase_id]
            removed = len(self.store.data["purchases"]) < before
            if removed:
                self.store.async_schedule_save()
            new_snapshot = self._build_snapshot_locked()

        if removed:
            self.async_set_updated_data(new_snapshot)
            async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)
        return removed

    async def async_undo_batch(self, batch_id: str) -> int:
        """Remove all purchases belonging to a multi-item sync batch in one click."""
        if not batch_id:
            return 0
        async with self._lock:
            purchases: list[dict[str, Any]] = self.store.data.get("purchases", [])
            kept = [p for p in purchases if p.get("batch_id") != batch_id]
            removed_count = len(purchases) - len(kept)
            csv_imports: list[dict[str, Any]] = self.store.data.get("csv_imports", [])
            csv_record = next((r for r in csv_imports if r.get("id") == batch_id), None)
            if csv_record is not None:
                self.store.data["csv_imports"] = [r for r in csv_imports if r is not csv_record]
            if removed_count > 0 or csv_record is not None:
                self.store.data["purchases"] = kept
                if csv_record is not None:
                    fname = csv_record.get("filename") or "ohne Dateiname"
                    self.store.append_event(
                        "csv_undo",
                        f"CSV-Import {fname} rückgängig gemacht ({removed_count} Käufe).",
                        count=removed_count,
                    )
                else:
                    self.store.append_event(
                        "batch_undo",
                        f"Stapel mit {removed_count} Einkäufen rückgängig gemacht.",
                        count=removed_count,
                    )
                self.store.async_schedule_save()
            new_snapshot = self._build_snapshot_locked()

        if removed_count > 0 or csv_record is not None:
            self.async_set_updated_data(new_snapshot)
            async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)
        return removed_count

    # ------------------------------------------------------------------ CSV import

    def _csv_context(self) -> CsvContext:
        return CsvContext(
            self.store.data.get("purchases", []),
            self.store.data.get("aliases", {}),
            dt_util.now().date(),
            lambda dt: dt_util.as_local(dt).date(),
        )

    @staticmethod
    def _csv_records(
        analysis: CsvAnalysis, import_id: str | None, now_iso: str
    ) -> list[dict[str, Any]]:
        return [
            {
                "id": uuid.uuid4().hex[:12],
                "datum": g.day.isoformat(),
                "recorded_at": now_iso,
                "raw_summary": g.raw_name,
                "raw_description": None,
                "quantity": g.qty,
                "ha_uid": None,
                "batch_id": import_id,
                "source": "csv",
                "status": "active",
            }
            for g in analysis.imported_groups
        ]

    def _csv_analyze_sync(self, req: CsvRequest) -> tuple[CsvContext, CsvAnalysis]:
        ctx = self._csv_context()
        return ctx, analyze(req, ctx)

    def _push_candidates(
        self, purchases: list[dict[str, Any]], today: date, now_utc: datetime
    ) -> set[str]:
        opts = self.forecast_options
        aliases = self.store.data.get("aliases", {})
        forecasts = compute_forecasts(
            purchases=purchases,
            aliases=aliases,
            item_settings=self.store.data.get("item_settings", {}),
            auto_push_state=self.store.data.get("auto_push_state", {}),
            options=opts,
            today=today,
            now_utc=now_utc,
        )
        open_index = index_open_items(self._last_open_items, aliases)
        return {
            fc.item_key
            for fc in forecasts
            if is_push_candidate(
                fc, scope=opts.auto_push_scope, min_confidence=opts.auto_push_min_confidence
            )
            and open_list_match(fc, open_index, aliases) is None
        }

    async def async_csv_preview(self, req: CsvRequest) -> dict[str, Any]:
        """Validate a CSV payload against this list without changing anything.

        Runs in the executor (50 000 rows take over a second) while holding the lock, so every
        writer waits and the data read from the worker thread cannot change underneath it.
        """
        async with self._lock:
            return await self.hass.async_add_executor_job(self._csv_preview_sync, req)

    def _csv_preview_sync(self, req: CsvRequest) -> dict[str, Any]:
        ctx = self._csv_context()
        analysis = analyze(req, ctx)
        existing: list[dict[str, Any]] = self.store.data.get("purchases", [])
        preview = serialize_preview(analysis, ctx)
        preview["limit"] = {
            "existing": len(existing),
            "max": MAX_IMPORT_PURCHASES,
            "exceeds": len(existing) + analysis.purchases > MAX_IMPORT_PURCHASES,
        }

        auto_push: dict[str, Any] = {"enabled": self.forecast_options.auto_push_enabled}
        if auto_push["enabled"] and analysis.purchases:
            now_utc = dt_util.utcnow()
            hypothetical = existing + self._csv_records(analysis, None, now_utc.isoformat())
            before = self._push_candidates(existing, ctx.today, now_utc)
            after = self._push_candidates(hypothetical, ctx.today, now_utc)
            auto_push["would_push"] = len(after)
            auto_push["newly"] = len(after - before)
        else:
            auto_push["would_push"] = 0
            auto_push["newly"] = 0
        preview["auto_push"] = auto_push
        preview["target"] = {"entry_id": self.entry.entry_id, "title": self.entry.title}
        return preview

    async def async_csv_import(
        self, req: CsvRequest, mapping: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Append validated CSV purchases (never replaces anything) under the lock."""
        async with self._lock:
            ctx, analysis = await self.hass.async_add_executor_job(self._csv_analyze_sync, req)
            purchases: list[dict[str, Any]] = self.store.data.setdefault("purchases", [])
            count = analysis.purchases
            if len(purchases) + count > MAX_IMPORT_PURCHASES:
                raise CsvImportError(
                    "too_many_purchases",
                    f"The list holds {len(purchases)} purchases; importing {count} more would "
                    f"exceed the limit of {MAX_IMPORT_PURCHASES}.",
                )

            import_id: str | None = None
            rng = analysis.date_range
            touched = {g.key for g in analysis.imported_groups}
            if count:
                import_id = uuid.uuid4().hex[:10]
                now_iso = dt_util.utcnow().isoformat()
                purchases.extend(self._csv_records(analysis, import_id, now_iso))
                records: list[dict[str, Any]] = self.store.data.setdefault("csv_imports", [])
                records.append(
                    {
                        "id": import_id,
                        "filename": req.filename,
                        "imported_at": now_iso,
                        "count": count,
                        "date_from": rng[0].isoformat() if rng else None,
                        "date_to": rng[1].isoformat() if rng else None,
                    }
                )
                if len(records) > MAX_IMPORT_RECORDS:
                    del records[: len(records) - MAX_IMPORT_RECORDS]
                self.store.append_event(
                    "csv_import",
                    f"CSV-Import {req.filename or 'ohne Dateiname'}: {count} Käufe übernommen.",
                    count=count,
                )
            clean_mapping = sanitize_mapping(mapping)
            if clean_mapping is not None:
                self.store.remember_csv_mapping(clean_mapping)
            if count or clean_mapping is not None:
                self.store.async_schedule_save()
            new_snapshot = await self.hass.async_add_executor_job(self._build_snapshot_locked)

        outcome: Counter[str] = Counter()
        if count:
            by_key = {f.item_key: f for f in new_snapshot.forecasts}
            for key in touched:
                fc = by_key.get(key)
                outcome[fc.group if fc is not None else "other"] += 1

        if count:
            self.async_set_updated_data(new_snapshot)
            async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)
        return {
            "import_id": import_id,
            "filename": req.filename,
            "imported": count,
            "new_articles": len(touched - ctx.existing_keys),
            "new_keys": sorted(touched - ctx.existing_keys)[:500],
            "articles": len(touched),
            "duplicates": analysis.duplicates,
            "skipped": dict(analysis.skipped),
            "skipped_total": analysis.skipped_total,
            "hints": dict(analysis.hints),
            "date_from": rng[0].isoformat() if rng else None,
            "date_to": rng[1].isoformat() if rng else None,
            "outcome": dict(outcome),
        }

    async def async_update_item_settings(
        self,
        item_key: str,
        *,
        ignored: bool | None = None,
        custom_display_name: str | None = None,
    ) -> dict[str, Any]:
        """Update item-specific settings (admin action).

        A new name counts for the product on the shopping list as well. The result says how that
        went; "taken" names the other product that already has this name.
        """
        outcome: dict[str, Any] | None = None
        async with self._lock:
            aliases = self.store.data.get("aliases", {})
            canon = resolve_canonical_key(item_key.strip(), aliases)
            settings_map = self.store.data.setdefault("item_settings", {})
            cur = settings_map.setdefault(
                canon, {"ignored": False, "custom_display_name": None, "snoozed_until": None}
            )
            if ignored is not None:
                cur["ignored"] = bool(ignored)
            if custom_display_name is not None:
                result = set_custom_name(self.store.data, canon, custom_display_name)
                outcome = {"status": result.status, "other": None}
            self.store.async_schedule_save()
            new_snapshot = self._build_snapshot_locked()
            if outcome is not None and result.status == "taken":
                other = next(
                    (f for f in new_snapshot.forecasts if f.item_key == result.other), None
                )
                if other is None:  # a name without purchases that leads to another product
                    outcome["status"] = "same"
                else:
                    outcome["other"] = {
                        "item_key": other.item_key,
                        "name": other.display_name,
                        "purchase_days": other.purchase_days,
                    }

        self.async_set_updated_data(new_snapshot)
        async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)
        return {**cur, "name_result": outcome}

    def name_questions(self) -> list[dict[str, Any]]:
        """Names on the list that may stand for a known product (see name_links.py).

        Only the panel needs them, so they are worked out on request and kept until something
        changes.
        """
        snap = self.data
        today = dt_util.now().date()
        basis = (
            snap.revision,
            tuple((it["summary"], it["description"]) for it in snap.open_items),
            today,
        )
        if self._name_questions is None or self._name_questions[0] != basis:
            data = self.store.data
            questions = find_name_questions(
                forecasts=snap.forecasts,
                open_items=snap.open_items,
                purchases=data.get("purchases", []),
                aliases=data.get("aliases", {}),
                item_settings=data.get("item_settings", {}),
                name_links=data.get("name_links", {}),
                today=today,
            )
            self._name_questions = (basis, questions)
        return self._name_questions[1]

    async def async_set_name_link(
        self, name_key: str, item_keys: list[str], *, own: bool = False
    ) -> str | None:
        """Answer the question which products a name on the list stands for (admin action).

        No products and not ``own``: the answer is taken back and the question returns.
        """
        async with self._lock:
            data = self.store.data
            question = next((q for q in self.name_questions() if q["key"] == name_key), None)
            previous = data.get("name_links", {}).get(name_key)
            if question is None and previous is None:
                raise ValueError("This name is not waiting for an answer.")
            name = question["name"] if question else previous["name"]
            before = copy.deepcopy(
                {k: data.get(k, {}) for k in ("aliases", "item_settings", "name_links")}
            )
            # Without the earlier answer the products stand on their own again.
            undo_name_link(data, name_key)
            target = None
            if item_keys or own:
                by_key = {f.item_key: f for f in self._build_snapshot_locked().forecasts}
                products = [
                    by_key[key]
                    for key in dict.fromkeys(
                        resolve_canonical_key(k.strip(), data["aliases"]) for k in item_keys
                    )
                    if key in by_key and key != name_key
                ]
                if not products and not own:
                    data.update(before)  # the earlier answer stays
                    raise ValueError("Unknown product.")
                products.sort(key=lambda f: -f.purchase_days)
                target = set_name_link(
                    data,
                    name_key,
                    name,
                    [f.item_key for f in products],
                    own=own,
                    shown_name=products[0].display_name if products else None,
                    now=dt_util.utcnow().isoformat(),
                )
            self.store.async_schedule_save()
            new_snapshot = self._build_snapshot_locked()

        self.async_set_updated_data(new_snapshot)
        async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)
        return target

    async def async_merge_items(self, source_key: str, target_key: str) -> None:
        """Merge source_key into target_key via alias map (admin action)."""
        async with self._lock:
            aliases: dict[str, str] = self.store.data.setdefault("aliases", {})
            src = resolve_canonical_key(source_key.strip(), aliases)
            dst = resolve_canonical_key(target_key.strip(), aliases)
            if not src or not dst or src == dst:
                raise ValueError("Source and target items must be distinct.")
            aliases[src] = dst
            # Re-point any aliases that previously targeted src directly to dst
            for k, v in list(aliases.items()):
                if v == src:
                    aliases[k] = dst
            self.store.async_schedule_save()
            new_snapshot = self._build_snapshot_locked()

        self.async_set_updated_data(new_snapshot)
        async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)

    async def async_unmerge_alias(self, alias_key: str) -> bool:
        """Remove a user-created alias mapping (admin action)."""
        async with self._lock:
            removed = separate_alias(
                self.store.data, alias_key.strip(), now=dt_util.utcnow().isoformat()
            )
            if removed:
                self.store.async_schedule_save()
            new_snapshot = self._build_snapshot_locked()

        if removed:
            self.async_set_updated_data(new_snapshot)
            async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)
        return removed

    async def async_import_backup(self, payload: Any) -> dict[str, int]:
        """Import JSON backup under lock and refresh forecasts (admin action)."""
        async with self._lock:
            counts = self.store.import_data(payload)
            new_snapshot = self._build_snapshot_locked()

        self.async_set_updated_data(new_snapshot)
        async_dispatcher_send(self.hass, SIGNAL_UPDATED, self.entry.entry_id)
        return counts
