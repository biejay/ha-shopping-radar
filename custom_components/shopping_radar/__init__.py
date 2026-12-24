"""The Shopping Radar integration."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import (
    Event,
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.typing import ConfigType

from .ai_assist import AiScanRunner
from .const import (
    DEFAULT_AUTO_PUSH_MIN_CONFIDENCE,
    DEFAULT_AUTO_PUSH_SCOPE,
    DOMAIN,
    PANEL_COMPONENT_NAME,
    PANEL_ICON,
    PANEL_TITLE_DE,
    PANEL_TITLE_EN,
    PANEL_URL_PATH,
    SERVICE_ADD_TO_LIST,
    SERVICE_GET_SUGGESTIONS,
    SERVICE_PUSH_DUE_ITEMS,
    SERVICE_RECORD_PURCHASE,
    SERVICE_SNOOZE_ITEM,
    SIGNAL_UPDATED,
    STATIC_URL_BASE,
    VALID_CONFIDENCE_TIERS,
    VALID_PUSH_SCOPES,
    VERSION,
)
from .coordinator import ShoppingRadarCoordinator
from .store import ShoppingRadarStore
from .websocket_api import async_register_websocket_commands

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]

# Required by hassfest whenever async_setup is defined
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


@dataclass
class ShoppingRadarRuntimeData:
    """Runtime objects attached to a loaded Shopping Radar ConfigEntry."""

    store: ShoppingRadarStore
    coordinator: ShoppingRadarCoordinator
    ai_scan: AiScanRunner


type ShoppingRadarConfigEntry = ConfigEntry[ShoppingRadarRuntimeData]


def _resolve_service_entry(hass: HomeAssistant, entry_id: str | None) -> ShoppingRadarConfigEntry:
    """Resolve target ConfigEntry for a domain service call."""
    if entry_id:
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
            raise ServiceValidationError(
                f"Shopping Radar entry '{entry_id}' is not found or not loaded."
            )
        return entry

    loaded = list(hass.config_entries.async_loaded_entries(DOMAIN))
    if not loaded:
        raise HomeAssistantError("No active Shopping Radar configuration entry loaded.")
    if len(loaded) > 1:
        raise ServiceValidationError(
            "Several Shopping Radar lists are configured; please pass entry_id."
        )
    return loaded[0]


def _register_domain_services(hass: HomeAssistant) -> None:
    """Register domain-level Home Assistant service actions once."""

    async def _handle_add_to_list(call: ServiceCall) -> None:
        entry = _resolve_service_entry(hass, call.data.get("entry_id"))
        item_key = str(call.data["item_key"]).strip()
        qty = call.data.get("quantity")
        await entry.runtime_data.coordinator.async_add_items_to_todo(
            [item_key], quantity=int(qty) if qty is not None else None
        )

    async def _handle_push_due_items(call: ServiceCall) -> None:
        entry = _resolve_service_entry(hass, call.data.get("entry_id"))
        scope = str(call.data.get("scope", DEFAULT_AUTO_PUSH_SCOPE))
        min_conf = str(call.data.get("min_confidence", DEFAULT_AUTO_PUSH_MIN_CONFIDENCE))
        await entry.runtime_data.coordinator.async_push_due_items(
            scope=scope, min_confidence=min_conf
        )

    async def _handle_snooze_item(call: ServiceCall) -> None:
        entry = _resolve_service_entry(hass, call.data.get("entry_id"))
        await entry.runtime_data.coordinator.async_snooze_item(
            str(call.data["item_key"]), int(call.data["days"])
        )

    async def _handle_record_purchase(call: ServiceCall) -> None:
        entry = _resolve_service_entry(hass, call.data.get("entry_id"))
        p_date: date | None = call.data.get("purchase_date")
        try:
            await entry.runtime_data.coordinator.async_record_manual_purchase(
                summary=str(call.data["summary"]),
                purchase_date=p_date,
                quantity=float(call.data.get("quantity", 1.0)),
            )
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err

    async def _handle_get_suggestions(call: ServiceCall) -> ServiceResponse:
        entry = _resolve_service_entry(hass, call.data.get("entry_id"))
        suggestions = entry.runtime_data.coordinator.data.suggestions
        shown = suggestions[: call.data["limit"]]
        return {
            "total": len(suggestions),
            "names": [fc.display_name for fc in shown],
            "items": [
                {
                    "item_key": fc.item_key,
                    "name": fc.display_name,
                    "status": fc.status,
                    "days_until_due": fc.days_until_due,
                    "last_purchase": fc.last_purchase,
                    "purchase_days": fc.purchase_days,
                }
                for fc in shown
            ],
        }

    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_SUGGESTIONS,
        _handle_get_suggestions,
        schema=vol.Schema(
            {
                vol.Optional("entry_id"): cv.string,
                vol.Optional("limit", default=10): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=100)
                ),
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_ADD_TO_LIST,
        _handle_add_to_list,
        schema=vol.Schema(
            {
                vol.Optional("entry_id"): cv.string,
                vol.Required("item_key"): cv.string,
                vol.Optional("quantity"): vol.All(vol.Coerce(int), vol.Range(min=1, max=99)),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_PUSH_DUE_ITEMS,
        _handle_push_due_items,
        schema=vol.Schema(
            {
                vol.Optional("entry_id"): cv.string,
                vol.Optional("scope", default=DEFAULT_AUTO_PUSH_SCOPE): vol.In(VALID_PUSH_SCOPES),
                vol.Optional("min_confidence", default=DEFAULT_AUTO_PUSH_MIN_CONFIDENCE): vol.In(
                    VALID_CONFIDENCE_TIERS
                ),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SNOOZE_ITEM,
        _handle_snooze_item,
        schema=vol.Schema(
            {
                vol.Optional("entry_id"): cv.string,
                vol.Required("item_key"): cv.string,
                vol.Required("days"): vol.All(vol.Coerce(int), vol.Range(min=0, max=365)),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_RECORD_PURCHASE,
        _handle_record_purchase,
        schema=vol.Schema(
            {
                vol.Optional("entry_id"): cv.string,
                vol.Required("summary"): cv.string,
                vol.Optional("purchase_date"): cv.date,
                vol.Optional("quantity", default=1.0): vol.All(
                    vol.Coerce(float), vol.Range(min=0.1, max=999.0)
                ),
            }
        ),
    )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up domain-wide static paths, extra card JS, WebSocket API, and services."""
    domain_state: dict[str, Any] = hass.data.setdefault(
        DOMAIN,
        {
            "panel_registered": False,
            "static_registered": False,
            "ws_registered": False,
            "services_registered": False,
        },
    )

    if not domain_state["static_registered"]:
        frontend_dir = Path(__file__).parent / "frontend"
        try:
            await hass.http.async_register_static_paths(
                [
                    StaticPathConfig(
                        STATIC_URL_BASE,
                        str(frontend_dir),
                        cache_headers=False,
                    )
                ]
            )
        except RuntimeError:
            _LOGGER.debug("Static path %s already registered", STATIC_URL_BASE)

        frontend.add_extra_js_url(hass, f"{STATIC_URL_BASE}/shopping-radar-card.js?v={VERSION}")
        domain_state["static_registered"] = True

    if not domain_state["ws_registered"]:
        async_register_websocket_commands(hass)
        domain_state["ws_registered"] = True

    if not domain_state["services_registered"]:
        _register_domain_services(hass)
        domain_state["services_registered"] = True

    return True


async def _async_options_updated(hass: HomeAssistant, entry: ShoppingRadarConfigEntry) -> None:
    """Apply updated ConfigEntry options live without reloading the entry."""
    await entry.runtime_data.coordinator.async_handle_options_updated()


async def async_setup_entry(hass: HomeAssistant, entry: ShoppingRadarConfigEntry) -> bool:
    """Set up Shopping Radar from a config entry."""
    domain_state = hass.data.setdefault(
        DOMAIN,
        {
            "panel_registered": False,
            "static_registered": False,
            "ws_registered": False,
            "services_registered": False,
        },
    )

    store = ShoppingRadarStore(hass, entry.entry_id)
    await store.async_load()

    coordinator = ShoppingRadarCoordinator(hass, entry, store)
    await coordinator.async_config_entry_first_refresh()
    coordinator.async_setup_listeners()
    entry.async_on_unload(coordinator.async_remove_listeners)

    entry.runtime_data = ShoppingRadarRuntimeData(
        store=store,
        coordinator=coordinator,
        ai_scan=AiScanRunner(hass, entry, store),
    )

    entry.async_on_unload(entry.add_update_listener(_async_options_updated))

    @callback
    def _stop_listeners(_event: Event[Any]) -> None:
        coordinator.async_remove_listeners()

    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, _stop_listeners))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if not domain_state["panel_registered"]:
        lang = (hass.config.language or "en").lower()
        sidebar_title = PANEL_TITLE_DE if lang.startswith("de") else PANEL_TITLE_EN
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=PANEL_URL_PATH,
            webcomponent_name=PANEL_COMPONENT_NAME,
            sidebar_title=sidebar_title,
            sidebar_icon=PANEL_ICON,
            module_url=f"{STATIC_URL_BASE}/shopping-radar-panel.js?v={VERSION}",
            embed_iframe=False,
            require_admin=False,
        )
        domain_state["panel_registered"] = True

    async_dispatcher_send(hass, SIGNAL_UPDATED, entry.entry_id)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ShoppingRadarConfigEntry) -> bool:
    """Unload a config entry and remove the sidebar panel when the last entry unloads."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if not unload_ok:
        return False

    entry.runtime_data.coordinator.async_remove_listeners()
    await entry.runtime_data.store.async_flush()

    remaining = [
        e for e in hass.config_entries.async_loaded_entries(DOMAIN) if e.entry_id != entry.entry_id
    ]
    domain_state = hass.data.get(DOMAIN)
    if not remaining and domain_state and domain_state.get("panel_registered"):
        frontend.async_remove_panel(hass, PANEL_URL_PATH)
        domain_state["panel_registered"] = False

    async_dispatcher_send(hass, SIGNAL_UPDATED, entry.entry_id)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ShoppingRadarConfigEntry) -> None:
    """Remove persistent storage file and any open repair issue when the entry is deleted."""
    ir.async_delete_issue(hass, DOMAIN, f"todo_entity_removed_{entry.entry_id}")
    store = ShoppingRadarStore(hass, entry.entry_id)
    await store.async_remove()
