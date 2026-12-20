"""Scalar count sensors for Einkaufsradar (zero Recorder attribute bloat)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EinkaufsradarConfigEntry
from .const import DOMAIN
from .coordinator import CoordinatorSnapshot, EinkaufsradarCoordinator


@dataclass(frozen=True, kw_only=True)
class EinkaufsradarSensorDescription(SensorEntityDescription):
    """Describe an Einkaufsradar scalar count sensor."""

    value_fn: Callable[[CoordinatorSnapshot], int]


SENSOR_DESCRIPTIONS: tuple[EinkaufsradarSensorDescription, ...] = (
    EinkaufsradarSensorDescription(
        key="overdue_items",
        translation_key="overdue_items",
        icon="mdi:cart-alert",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda snap: snap.overdue_count,
    ),
    EinkaufsradarSensorDescription(
        key="due_soon_items",
        translation_key="due_soon_items",
        icon="mdi:cart-clock",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda snap: snap.due_soon_count,
    ),
    EinkaufsradarSensorDescription(
        key="tracked_products",
        translation_key="tracked_products",
        icon="mdi:radar",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda snap: snap.tracked_count,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EinkaufsradarConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Einkaufsradar scalar sensors for a config entry."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        EinkaufsradarSensor(coordinator, entry, desc) for desc in SENSOR_DESCRIPTIONS
    )


class EinkaufsradarSensor(CoordinatorEntity[EinkaufsradarCoordinator], SensorEntity):
    """Representation of a lean Einkaufsradar count sensor."""

    _attr_has_entity_name = True
    entity_description: EinkaufsradarSensorDescription

    def __init__(
        self,
        coordinator: EinkaufsradarCoordinator,
        entry: EinkaufsradarConfigEntry,
        description: EinkaufsradarSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            entry_type=DeviceEntryType.SERVICE,
            name=f"Einkaufsradar ({entry.title})",
            manufacturer="Einkaufsradar",
            model="Shopping Forecast Engine",
        )

    @property
    def native_value(self) -> int:
        """Return the scalar item count."""
        return self.entity_description.value_fn(self.coordinator.data)
