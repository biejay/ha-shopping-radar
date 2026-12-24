"""Count sensors for Shopping Radar (no attributes in the Recorder)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import ShoppingRadarConfigEntry
from .const import DOMAIN
from .coordinator import CoordinatorSnapshot, ShoppingRadarCoordinator


@dataclass(frozen=True, kw_only=True)
class ShoppingRadarSensorDescription(SensorEntityDescription):
    """Describe an Shopping Radar scalar count sensor."""

    value_fn: Callable[[CoordinatorSnapshot], int]
    # Product names for templates; never written to the Recorder (see _unrecorded_attributes)
    products_fn: Callable[[CoordinatorSnapshot], list[str]] | None = None


SENSOR_DESCRIPTIONS: tuple[ShoppingRadarSensorDescription, ...] = (
    ShoppingRadarSensorDescription(
        key="suggestions",
        translation_key="suggestions",
        icon="mdi:cart-plus",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda snap: len(snap.suggestions),
        products_fn=lambda snap: [fc.display_name for fc in snap.suggestions],
    ),
    ShoppingRadarSensorDescription(
        key="overdue_items",
        translation_key="overdue_items",
        icon="mdi:cart-alert",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda snap: snap.overdue_count,
    ),
    ShoppingRadarSensorDescription(
        key="due_soon_items",
        translation_key="due_soon_items",
        icon="mdi:cart-clock",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda snap: snap.due_soon_count,
    ),
    ShoppingRadarSensorDescription(
        key="tracked_products",
        translation_key="tracked_products",
        icon="mdi:radar",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda snap: snap.tracked_count,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ShoppingRadarConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Shopping Radar scalar sensors for a config entry."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        ShoppingRadarSensor(coordinator, entry, desc) for desc in SENSOR_DESCRIPTIONS
    )


class ShoppingRadarSensor(CoordinatorEntity[ShoppingRadarCoordinator], SensorEntity):
    """Representation of a lean Shopping Radar count sensor."""

    _attr_has_entity_name = True
    _unrecorded_attributes = frozenset({"products"})
    entity_description: ShoppingRadarSensorDescription

    def __init__(
        self,
        coordinator: ShoppingRadarCoordinator,
        entry: ShoppingRadarConfigEntry,
        description: ShoppingRadarSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            entry_type=DeviceEntryType.SERVICE,
            name=f"Shopping Radar ({entry.title})",
            manufacturer="Shopping Radar",
            model="Shopping Forecast Engine",
        )

    @property
    def native_value(self) -> int:
        """Return the scalar item count."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the suggested products, best first."""
        if self.entity_description.products_fn is None:
            return None
        return {"products": self.entity_description.products_fn(self.coordinator.data)}
