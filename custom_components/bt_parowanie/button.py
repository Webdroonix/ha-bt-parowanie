from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import async_add_flow
from .const import DOMAIN, SLOTS


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coord = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SlotButton(coord, entry, i) for i in range(1, SLOTS + 1)])


class SlotButton(CoordinatorEntity, ButtonEntity):
    """Przycisk 'Dodaj' dla N-tego wykrytego urządzenia (niedostępny, gdy slot pusty)."""

    _attr_icon = "mdi:bluetooth-connect"

    def __init__(self, coordinator, entry: ConfigEntry, slot: int) -> None:
        super().__init__(coordinator)
        self._slot = slot
        self._attr_unique_id = f"{entry.entry_id}_slot_{slot}"
        self.entity_id = f"button.parowanie_slot_{slot}"

    @property
    def _dev(self) -> dict | None:
        found = (self.coordinator.data or {}).get("found", [])
        return found[self._slot - 1] if len(found) >= self._slot else None

    @property
    def available(self) -> bool:
        return self._dev is not None

    @property
    def name(self) -> str:
        d = self._dev
        return d["name"] if d else f"Wolne miejsce {self._slot}"

    @property
    def icon(self) -> str:
        d = self._dev
        if not d:
            return "mdi:bluetooth-off"
        return "mdi:bluetooth-connect" if d["type"] == "Bluetooth" else "mdi:wifi-plus"

    @property
    def extra_state_attributes(self) -> dict:
        d = self._dev or {}
        return {"integracja": d.get("integration"), "polaczenie": d.get("type"), "flow_id": d.get("flow_id")}

    async def async_press(self) -> None:
        d = self._dev
        if d:
            await async_add_flow(self.hass, d["flow_id"], d["name"])
            await self.coordinator.async_request_refresh()
