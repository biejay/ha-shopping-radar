"""Tests for multi-entry setup, reload, unload, and domain sidebar panel lifecycle."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.core import HomeAssistant

from custom_components.shopping_radar.const import (
    CONF_TODO_ENTITY_ID,
    DOMAIN,
    PANEL_URL_PATH,
)


async def _setup_entry_via_flow(hass: HomeAssistant, entity_id: str):
    init = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    res = await hass.config_entries.flow.async_configure(
        init["flow_id"], {CONF_TODO_ENTITY_ID: entity_id}
    )
    await hass.async_block_till_done()
    return res["result"]


async def test_multi_entry_panel_lifecycle_reload_and_unload(
    hass: HomeAssistant,
    register_todo_entity,
) -> None:
    """Panel registers once for domain, survives reloads & 2nd entry, removes on last unload."""
    await register_todo_entity("supermarkt", "Supermarkt")
    await register_todo_entity("drogerie", "Drogerie")

    # 1. First entry registers sidebar panel
    entry1 = await _setup_entry_via_flow(hass, "todo.supermarkt")
    assert hass.data[DOMAIN]["panel_registered"] is True
    assert PANEL_URL_PATH in hass.data.get("frontend_panels", {})

    # 2. Second entry does NOT crash with Overwriting panel
    entry2 = await _setup_entry_via_flow(hass, "todo.drogerie")
    assert hass.data[DOMAIN]["panel_registered"] is True
    assert PANEL_URL_PATH in hass.data.get("frontend_panels", {})

    # 3. Reloading entry1 keeps panel intact
    assert await hass.config_entries.async_reload(entry1.entry_id)
    await hass.async_block_till_done()
    assert hass.data[DOMAIN]["panel_registered"] is True
    assert PANEL_URL_PATH in hass.data.get("frontend_panels", {})

    # 4. Unloading entry1 while entry2 is still loaded keeps panel registered!
    assert await hass.config_entries.async_unload(entry1.entry_id)
    await hass.async_block_till_done()
    assert hass.data[DOMAIN]["panel_registered"] is True
    assert PANEL_URL_PATH in hass.data.get("frontend_panels", {})

    # 5. Unloading entry2 (the last remaining loaded entry) removes the sidebar panel!
    assert await hass.config_entries.async_unload(entry2.entry_id)
    await hass.async_block_till_done()
    assert hass.data[DOMAIN]["panel_registered"] is False
    assert PANEL_URL_PATH not in hass.data.get("frontend_panels", {})

    # 6. Removing entry cleans up without error
    await hass.config_entries.async_remove(entry2.entry_id)
    await hass.async_block_till_done()
