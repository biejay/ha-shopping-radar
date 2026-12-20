"""Config flow and options flow for Shopping Radar."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import selector

from .const import (
    CONF_AI_ENTITY_ID,
    CONF_APPEND_SOURCE_TAG,
    CONF_AUTO_PUSH_ENABLED,
    CONF_AUTO_PUSH_MIN_CONFIDENCE,
    CONF_AUTO_PUSH_SCOPE,
    CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE,
    CONF_ENTITY_REGISTRY_ID,
    CONF_IGNORE_LONG_GAPS,
    CONF_MAX_DUE_SOON_DAYS,
    CONF_MAX_IQR_RATIO,
    CONF_MAX_MISSED_CYCLES,
    CONF_QUANTITY_FACTOR_ENABLED,
    CONF_TODO_ENTITY_ID,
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
    VALID_CONFIDENCE_TIERS,
    VALID_PUSH_SCOPES,
)


def _build_options_schema(current: dict[str, Any]) -> vol.Schema:
    """Build the unified OptionsFlow schema using modern Home Assistant selectors."""
    return vol.Schema(
        {
            vol.Required(
                CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE,
                default=bool(
                    current.get(
                        CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE,
                        DEFAULT_DISAPPEARANCE_COUNTS_AS_PURCHASE,
                    )
                ),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_AUTO_PUSH_ENABLED,
                default=bool(current.get(CONF_AUTO_PUSH_ENABLED, DEFAULT_AUTO_PUSH_ENABLED)),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_AUTO_PUSH_SCOPE,
                default=str(current.get(CONF_AUTO_PUSH_SCOPE, DEFAULT_AUTO_PUSH_SCOPE)),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=list(VALID_PUSH_SCOPES),
                    translation_key=CONF_AUTO_PUSH_SCOPE,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(
                CONF_AUTO_PUSH_MIN_CONFIDENCE,
                default=str(
                    current.get(
                        CONF_AUTO_PUSH_MIN_CONFIDENCE,
                        DEFAULT_AUTO_PUSH_MIN_CONFIDENCE,
                    )
                ),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=list(VALID_CONFIDENCE_TIERS),
                    translation_key=CONF_AUTO_PUSH_MIN_CONFIDENCE,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(
                CONF_MAX_DUE_SOON_DAYS,
                default=int(current.get(CONF_MAX_DUE_SOON_DAYS, DEFAULT_MAX_DUE_SOON_DAYS)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1,
                    max=14,
                    step=1,
                    mode=selector.NumberSelectorMode.SLIDER,
                )
            ),
            vol.Required(
                CONF_MAX_MISSED_CYCLES,
                default=float(current.get(CONF_MAX_MISSED_CYCLES, DEFAULT_MAX_MISSED_CYCLES)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1.5,
                    max=10.0,
                    step=0.5,
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_MAX_IQR_RATIO,
                default=float(current.get(CONF_MAX_IQR_RATIO, DEFAULT_MAX_IQR_RATIO)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0.5,
                    max=5.0,
                    step=0.1,
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_QUANTITY_FACTOR_ENABLED,
                default=bool(
                    current.get(CONF_QUANTITY_FACTOR_ENABLED, DEFAULT_QUANTITY_FACTOR_ENABLED)
                ),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_IGNORE_LONG_GAPS,
                default=bool(current.get(CONF_IGNORE_LONG_GAPS, DEFAULT_IGNORE_LONG_GAPS)),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_APPEND_SOURCE_TAG,
                default=bool(current.get(CONF_APPEND_SOURCE_TAG, DEFAULT_APPEND_SOURCE_TAG)),
            ): selector.BooleanSelector(),
        }
    )


DISAPPEARANCE_MODE_AUTO = "auto"
DISAPPEARANCE_MODE_YES = "yes"
DISAPPEARANCE_MODE_NO = "no"
DISAPPEARANCE_MODES = (DISAPPEARANCE_MODE_AUTO, DISAPPEARANCE_MODE_YES, DISAPPEARANCE_MODE_NO)

# Integrations whose to-do lists drop completed items instead of reporting them as completed.
PLATFORMS_WITHOUT_COMPLETED_ITEMS = frozenset({"todoist"})


def resolve_disappearance_mode(choice: Any, platform: str | None) -> bool:
    """Resolve the auto/yes/no choice (or a legacy bool) into the stored boolean option."""
    if isinstance(choice, bool):
        return choice
    if choice == DISAPPEARANCE_MODE_YES:
        return True
    if choice == DISAPPEARANCE_MODE_NO:
        return False
    if platform is None:
        return DEFAULT_DISAPPEARANCE_COUNTS_AS_PURCHASE
    return platform in PLATFORMS_WITHOUT_COMPLETED_ITEMS


class ShoppingRadarConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Shopping Radar."""

    VERSION = 1
    MINOR_VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return ShoppingRadarOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Handle the initial setup step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            entity_id = str(user_input[CONF_TODO_ENTITY_ID]).strip()
            ent_reg = er.async_get(self.hass)
            reg_entry = ent_reg.async_get(entity_id)

            state = self.hass.states.get(entity_id)
            if reg_entry is None and state is None:
                errors[CONF_TODO_ENTITY_ID] = "entity_not_found"
            else:
                registry_uuid = reg_entry.id if reg_entry is not None else None
                unique_id = registry_uuid or entity_id

                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()

                friendly_name = (
                    (state.name if state is not None else None)
                    or (reg_entry.original_name if reg_entry is not None else None)
                    or entity_id
                )

                disappearance_opt = resolve_disappearance_mode(
                    user_input.get(CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE),
                    reg_entry.platform if reg_entry is not None else None,
                )

                return self.async_create_entry(
                    title=str(friendly_name),
                    data={
                        CONF_TODO_ENTITY_ID: entity_id,
                        CONF_ENTITY_REGISTRY_ID: registry_uuid,
                    },
                    options={
                        CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE: bool(disappearance_opt),
                        CONF_AUTO_PUSH_ENABLED: DEFAULT_AUTO_PUSH_ENABLED,
                        CONF_AUTO_PUSH_SCOPE: DEFAULT_AUTO_PUSH_SCOPE,
                        CONF_AUTO_PUSH_MIN_CONFIDENCE: DEFAULT_AUTO_PUSH_MIN_CONFIDENCE,
                        CONF_MAX_DUE_SOON_DAYS: DEFAULT_MAX_DUE_SOON_DAYS,
                        CONF_MAX_MISSED_CYCLES: DEFAULT_MAX_MISSED_CYCLES,
                        CONF_MAX_IQR_RATIO: DEFAULT_MAX_IQR_RATIO,
                        CONF_QUANTITY_FACTOR_ENABLED: DEFAULT_QUANTITY_FACTOR_ENABLED,
                        CONF_IGNORE_LONG_GAPS: DEFAULT_IGNORE_LONG_GAPS,
                        CONF_APPEND_SOURCE_TAG: DEFAULT_APPEND_SOURCE_TAG,
                        CONF_AI_ENTITY_ID: DEFAULT_AI_ENTITY_ID,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_TODO_ENTITY_ID): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="todo")
                ),
                vol.Required(
                    CONF_DISAPPEARANCE_COUNTS_AS_PURCHASE,
                    default=DISAPPEARANCE_MODE_AUTO,
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=list(DISAPPEARANCE_MODES),
                        translation_key="disappearance_mode",
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)


class ShoppingRadarOptionsFlow(OptionsFlow):
    """Handle Shopping Radar options without triggering an entry reload."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            merged = {**self.config_entry.options, **user_input}
            return self.async_create_entry(title="", data=merged)

        return self.async_show_form(
            step_id="init",
            data_schema=_build_options_schema(dict(self.config_entry.options)),
        )
