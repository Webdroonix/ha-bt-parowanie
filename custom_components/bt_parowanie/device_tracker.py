from __future__ import annotations

from homeassistant.components.device_tracker import ScannerEntity, SourceType
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .sledzenie import SYGNAL_NOWE, SYGNAL_STAN


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    s = hass.data[f"{DOMAIN}_sledzenie"]

    @callback
    def _nowe(adres: str) -> None:
        async_add_entities([Obecnosc(s, adres)])

    async_add_entities([Obecnosc(s, a) for a in s.urz])
    entry.async_on_unload(async_dispatcher_connect(hass, SYGNAL_NOWE, _nowe))


class Obecnosc(ScannerEntity):
    """Urządzenie w domu / poza domem, można je przypisać do osoby."""

    _attr_should_poll = False

    def __init__(self, sledzenie, adres: str) -> None:
        self._s, self._adres = sledzenie, adres
        self._attr_name = f"{sledzenie.urz[adres]['nazwa']} (Bluetooth)"

    @property
    def unique_id(self) -> str:
        return f"{DOMAIN}_{self._adres}"

    @property
    def entity_registry_enabled_default(self) -> bool:
        return True

    @property
    def source_type(self) -> SourceType:
        return SourceType.BLUETOOTH

    @property
    def available(self) -> bool:
        return self._s.stan.get(self._adres) is not None

    @property
    def is_connected(self) -> bool:
        return bool(self._s.stan.get(self._adres))

    @property
    def icon(self) -> str:
        return "mdi:cellphone-check" if self.is_connected else "mdi:cellphone-off"

    @property
    def extra_state_attributes(self) -> dict:
        t = self._s.widziany.get(self._adres)
        return {"ostatnio_widziany": dt_util.utc_from_timestamp(t).isoformat() if t else None}

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(async_dispatcher_connect(self.hass, SYGNAL_STAN, self._odswiez))

    @callback
    def _odswiez(self) -> None:
        self.async_write_ha_state()
