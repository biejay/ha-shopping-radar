"""Tests for Shopping Radar ConfigFlow and reload-free OptionsFlow."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er

from custom_components.shopping_radar.config_flow import (
    DISAPPEARANCE_MODE_AUTO,
    DISAPPEARANCE_MODE_NO,
    DISAPPEARANCE_MODE_YES,
)
from custom_components.shopping_radar.const import (
    CONF_AUTO_PUSH_ENABLED,
    CONF_AUTO_PUSH_MIN_CONFIDENCE,
    CONF_AUTO_PUSH_SCOPE,
    CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE,
    CONF_ENTITY_REGISTRY_ID,
    CONF_MAX_DUE_SOON_DAYS,
    CONF_MAX_IQR_RATIO,
    CONF_MAX_MISSED_CYCLES,
    CONF_QUANTITY_FACTOR_ENABLED,
    CONF_TODO_ENTITY_ID,
    DOMAIN,
)


async def test_config_flow_uses_entity_registry_uuid_and_prevents_duplicates(
    hass: HomeAssistant,
    register_todo_entity,
) -> None:
    """Config flow sets unique_id to Entity Registry UUID and aborts on duplicate list."""
    todo_entity = await register_todo_entity("shopping_list", "Einkaufsliste")
    expected_uuid = todo_entity.registry_entry.id

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_TODO_ENTITY_ID: "todo.shopping_list",
            CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE: DISAPPEARANCE_MODE_NO,
        },
    )
    assert result2["type"] is FlowResultType.CREATE_ENTRY
    assert result2["title"] == "Einkaufsliste"
    entry = result2["result"]
    assert entry.unique_id == expected_uuid
    assert entry.data[CONF_ENTITY_REGISTRY_ID] == expected_uuid

    # Attempting to add the exact same list again must abort with already_configured
    dup = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    dup2 = await hass.config_entries.flow.async_configure(
        dup["flow_id"],
        {CONF_TODO_ENTITY_ID: "todo.shopping_list"},
    )
    assert dup2["type"] is FlowResultType.ABORT
    assert dup2["reason"] == "already_configured"


async def test_config_flow_missing_entity_error(hass: HomeAssistant) -> None:
    """Selecting a non-existent todo entity returns a clean form validation error."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_TODO_ENTITY_ID: "todo.does_not_exist"},
    )
    assert result2["type"] is FlowResultType.FORM
    assert result2["errors"] == {CONF_TODO_ENTITY_ID: "entity_not_found"}


async def test_options_flow_updates_live_without_reloading_entry(
    hass: HomeAssistant,
    register_todo_entity,
) -> None:
    """OptionsFlow updates entry.options in place without replacing the Coordinator instance."""
    await register_todo_entity("shopping_list", "Einkaufsliste")

    init = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    created = await hass.config_entries.flow.async_configure(
        init["flow_id"],
        {CONF_TODO_ENTITY_ID: "todo.shopping_list"},
    )
    await hass.async_block_till_done()

    entry = created["result"]
    coord_before = entry.runtime_data.coordinator

    opt_init = await hass.config_entries.options.async_init(entry.entry_id)
    assert opt_init["type"] is FlowResultType.FORM

    opt_done = await hass.config_entries.options.async_configure(
        opt_init["flow_id"],
        user_input={
            CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE: True,
            CONF_AUTO_PUSH_ENABLED: False,
            CONF_AUTO_PUSH_SCOPE: "overdue",
            CONF_AUTO_PUSH_MIN_CONFIDENCE: "high",
            CONF_MAX_DUE_SOON_DAYS: 4,
            CONF_MAX_MISSED_CYCLES: 4.0,
            CONF_MAX_IQR_RATIO: 1.2,
            CONF_QUANTITY_FACTOR_ENABLED: False,
        },
    )
    assert opt_done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    # Coordinator object identity did NOT change (no destructive entry reload!)
    assert entry.runtime_data.coordinator is coord_before
    assert coord_before.disappearance_counts_as_purchase is True
    assert coord_before.forecast_options.max_due_soon_days == 4


async def test_config_flow_auto_detects_todoist_platform(hass: HomeAssistant) -> None:
    """Default 'auto' enables disappearance mode for todoist and disables for others."""
    ent_reg = er.async_get(hass)
    todoist_reg = ent_reg.async_get_or_create(
        domain="todo",
        platform="todoist",
        unique_id="todoist_list_1",
        suggested_object_id="todoist_einkauf",
    )
    hass.states.async_set(todoist_reg.entity_id, "0", {"friendly_name": "Todoist Einkauf"})

    local_reg = ent_reg.async_get_or_create(
        domain="todo",
        platform="local_todo",
        unique_id="local_list_1",
        suggested_object_id="lokal_einkauf",
    )
    hass.states.async_set(local_reg.entity_id, "0", {"friendly_name": "Lokal Einkauf"})

    # 1. Default ('auto') on Todoist -> True
    f1 = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    r1 = await hass.config_entries.flow.async_configure(
        f1["flow_id"],
        {
            CONF_TODO_ENTITY_ID: todoist_reg.entity_id,
            CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE: DISAPPEARANCE_MODE_AUTO,
        },
    )
    assert r1["type"] is FlowResultType.CREATE_ENTRY
    assert r1["result"].options[CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE] is True

    # 2. Default ('auto') on local_todo -> False
    f2 = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    r2 = await hass.config_entries.flow.async_configure(
        f2["flow_id"],
        {CONF_TODO_ENTITY_ID: local_reg.entity_id},
    )
    assert r2["type"] is FlowResultType.CREATE_ENTRY
    assert r2["result"].options[CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE] is False

    # 3. Explicit 'yes' overrides non-Todoist platform -> True
    bring_reg = ent_reg.async_get_or_create(
        domain="todo",
        platform="bring",
        unique_id="bring_list_1",
        suggested_object_id="bring_einkauf",
    )
    hass.states.async_set(bring_reg.entity_id, "0", {"friendly_name": "Bring Einkauf"})
    f3 = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    r3 = await hass.config_entries.flow.async_configure(
        f3["flow_id"],
        {
            CONF_TODO_ENTITY_ID: bring_reg.entity_id,
            CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE: DISAPPEARANCE_MODE_YES,
        },
    )
    assert r3["type"] is FlowResultType.CREATE_ENTRY
    assert r3["result"].options[CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE] is True

