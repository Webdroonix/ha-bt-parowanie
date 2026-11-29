from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coord = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([Wykryte(coord, entry), WPoblizu(coord, entry), Pozostalo(coord, entry)])


class Wykryte(CoordinatorEntity, SensorEntity):
    _attr_icon = "mdi:bluetooth-audio"
    _attr_native_unit_of_measurement = "urządzeń"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_wykryte"
        self._attr_name = "Wykryte urządzenia do dodania"
        self.entity_id = "sensor.parowanie_wykryte"

    @property
    def native_value(self) -> int:
        return len((self.coordinator.data or {}).get("found", []))

    @property
    def extra_state_attributes(self) -> dict:
        return {"urzadzenia": (self.coordinator.data or {}).get("found", [])}


class WPoblizu(CoordinatorEntity, SensorEntity):
    _attr_icon = "mdi:bluetooth"
    _attr_native_unit_of_measurement = "urządzeń"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_w_poblizu"
        self._attr_name = "Bluetooth w pobliżu"
        self.entity_id = "sensor.parowanie_w_poblizu"

    @property
    def native_value(self) -> int:
        return len((self.coordinator.data or {}).get("nearby", []))

    @property
    def extra_state_attributes(self) -> dict:
        return {"urzadzenia": (self.coordinator.data or {}).get("nearby", [])}


class Pozostalo(CoordinatorEntity, SensorEntity):
    _attr_icon = "mdi:timer-sand"
    _attr_native_unit_of_measurement = "s"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_pozostalo"
        self._attr_name = "Parowanie – pozostało"
        self.entity_id = "sensor.parowanie_pozostalo"

    @property
    def native_value(self) -> int:
        return self.coordinator.remaining
