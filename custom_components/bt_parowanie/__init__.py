"""Parowanie Bluetooth – dodawanie wykrytych urządzeń jednym kliknięciem (jak w telefonie)."""
from __future__ import annotations

import logging
from datetime import timedelta
from homeassistant.util import dt as dt_util
from typing import Any

import voluptuous as vol

from homeassistant.components import bluetooth, persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.loader import async_get_integration

from .const import DISCOVERY_SOURCES, DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.BUTTON, Platform.SENSOR, Platform.SWITCH]
PAIRING_SECONDS = 120


class ParowanieCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Co kilka sekund zbiera wykryte urządzenia i to, co słychać przez Bluetooth."""

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=timedelta(seconds=SCAN_INTERVAL))
        self._names: dict[str, str] = {}
        self.pairing_until = None
        self.attempted: set[str] = set()
        self.added: list[str] = []

    @property
    def pairing(self) -> bool:
        return self.pairing_until is not None and dt_util.utcnow() < self.pairing_until

    @property
    def remaining(self) -> int:
        if not self.pairing:
            return 0
        return max(0, int((self.pairing_until - dt_util.utcnow()).total_seconds()))

    async def start_pairing(self, seconds: int = PAIRING_SECONDS) -> None:
        self.pairing_until = dt_util.utcnow() + timedelta(seconds=seconds)
        self.attempted = set()
        self.added = []
        self.update_interval = timedelta(seconds=2)
        await self.async_request_refresh()

    async def stop_pairing(self) -> None:
        self.pairing_until = None
        self.update_interval = timedelta(seconds=SCAN_INTERVAL)
        await self.async_request_refresh()

    async def _integration_name(self, domain: str) -> str:
        if domain not in self._names:
            try:
                self._names[domain] = (await async_get_integration(self.hass, domain)).name
            except Exception:  # noqa: BLE001
                self._names[domain] = domain
        return self._names[domain]

    async def _async_update_data(self) -> dict[str, Any]:
        found: list[dict[str, Any]] = []
        for flow in self.hass.config_entries.flow.async_progress():
            ctx = flow.get("context", {})
            source = ctx.get("source")
            if source not in DISCOVERY_SOURCES:
                continue
            ph = ctx.get("title_placeholders") or {}
            integ = await self._integration_name(flow["handler"])
            name = ph.get("name") or ph.get("title") or integ
            found.append({
                "flow_id": flow["flow_id"],
                "name": str(name),
                "integration": integ,
                "domain": flow["handler"],
                "type": DISCOVERY_SOURCES[source],
            })
        found.sort(key=lambda d: (d["type"] != "Bluetooth", d["name"].lower()))

        nearby: list[dict[str, Any]] = []
        try:
            for info in bluetooth.async_discovered_service_info(self.hass, connectable=False):
                if info.name and info.name.replace(":", "").replace("-", "") != info.address.replace(":", ""):
                    nearby.append({"name": info.name, "address": info.address, "rssi": info.rssi})
        except Exception:  # noqa: BLE001
            pass
        seen: dict[str, dict] = {}
        for d in sorted(nearby, key=lambda d: -(d["rssi"] or -200)):
            seen.setdefault(d["name"], d)
        # tryb parowania (jak "permit join" w Zigbee): wszystko nowe dodaje się samo
        if self.pairing_until is not None:
            if self.pairing:
                for d in found:
                    if d["flow_id"] in self.attempted:
                        continue
                    self.attempted.add(d["flow_id"])
                    res = await async_add_flow(self.hass, d["flow_id"], d["name"])
                    if res == "added":
                        self.added.append(d["name"])
            else:
                self.pairing_until = None
                self.update_interval = timedelta(seconds=SCAN_INTERVAL)
                persistent_notification.async_create(
                    self.hass,
                    ("Dodano: " + ", ".join(self.added)) if self.added else "Nie znaleziono nowych urządzeń.",
                    title="🔵 Parowanie zakończone", notification_id=f"{DOMAIN}_koniec")
        return {"found": found, "nearby": list(seen.values())[:25], "pairing": self.pairing,
                "remaining": self.remaining, "added": list(self.added)}


async def async_add_flow(hass: HomeAssistant, flow_id: str, name: str = "") -> str:
    """Przechodzi przez kreator dodawania. Zwraca: added / needs_input / aborted / gone."""
    label = name or "Urządzenie"
    try:
        result = None
        for _ in range(5):
            result = await hass.config_entries.flow.async_configure(flow_id, {})
            if result["type"] != FlowResultType.FORM:
                break
            schema = result.get("data_schema")
            required = []
            if schema is not None:
                for key in getattr(schema, "schema", {}):
                    if isinstance(key, vol.Required) and key.default is vol.UNDEFINED:
                        required.append(str(key.schema))
            if required:
                persistent_notification.async_create(
                    hass,
                    f"**{label}** potrzebuje dodatkowych danych ({', '.join(required)}).\n\n"
                    "Dokończ dodawanie w [Ustawienia → Urządzenia i usługi](/config/integrations/dashboard).",
                    title="🔵 Parowanie – potrzebna pomoc",
                    notification_id=f"{DOMAIN}_{flow_id}",
                )
                return "needs_input"
        if result and result["type"] == FlowResultType.CREATE_ENTRY:
            persistent_notification.async_create(
                hass, f"✅ **{label}** zostało dodane do domu.", title="🔵 Parowanie Bluetooth",
                notification_id=f"{DOMAIN}_{flow_id}",
            )
            return "added"
        reason = (result or {}).get("reason", "nieznany powód")
        persistent_notification.async_create(
            hass, f"Nie udało się dodać **{label}** ({reason}).", title="🔵 Parowanie Bluetooth",
            notification_id=f"{DOMAIN}_{flow_id}",
        )
        return "aborted"
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Parowanie %s nie powiodło się: %s", flow_id, err)
        return "gone"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = ParowanieCoordinator(hass)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def _dodaj(call: ServiceCall) -> None:
        await async_add_flow(hass, call.data["flow_id"])
        await coordinator.async_request_refresh()

    async def _ignoruj(call: ServiceCall) -> None:
        try:
            hass.config_entries.flow.async_abort(call.data["flow_id"])
        except Exception:  # noqa: BLE001
            pass
        await coordinator.async_request_refresh()

    hass.services.async_register(DOMAIN, "dodaj", _dodaj, schema=vol.Schema({vol.Required("flow_id"): str}))
    hass.services.async_register(DOMAIN, "ignoruj", _ignoruj, schema=vol.Schema({vol.Required("flow_id"): str}))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        hass.services.async_remove(DOMAIN, "dodaj")
        hass.services.async_remove(DOMAIN, "ignoruj")
    return ok
