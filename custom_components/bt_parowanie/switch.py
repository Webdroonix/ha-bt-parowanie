from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([TrybParowania(hass.data[DOMAIN][entry.entry_id], entry)])


class TrybParowania(CoordinatorEntity, SwitchEntity):
    """Jak 'Permit join' w Zigbee: przez 2 minuty każde nowe urządzenie dodaje się samo."""

    _attr_name = "Sparuj urządzenie"

    def __init__(self, coordinator, entry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_tryb_parowania"
        self.entity_id = "switch.parowanie_tryb"

    @property
    def is_on(self) -> bool:
        return self.coordinator.pairing

    @property
    def icon(self) -> str:
        return "mdi:bluetooth-audio" if self.is_on else "mdi:bluetooth-connect"

    @property
    def extra_state_attributes(self) -> dict:
        r = self.coordinator.last_result or {}
        return {"pozostalo_s": self.coordinator.remaining, "dodane": list(self.coordinator.added),
                "cel": self.coordinator.target, "wynik": r.get("wiadomosc"), "wynik_nazwa": r.get("nazwa"),
                "wynik_ok": r.get("ok"), "wynik_czas": r.get("czas")}

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.start_pairing()

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.stop_pairing()
