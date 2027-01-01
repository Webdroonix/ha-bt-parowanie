"""Parowanie Bluetooth – dodawanie wykrytych urządzeń jednym kliknięciem (jak w telefonie)."""
from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path
from datetime import timedelta
from homeassistant.util import dt as dt_util
from typing import Any

import voluptuous as vol

from homeassistant.components import bluetooth, persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.loader import async_get_integration

from . import glosniki
from .sledzenie import Sledzenie
from .const import DISCOVERY_SOURCES, DOMAIN, MANUFACTURERS, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.BUTTON, Platform.DEVICE_TRACKER, Platform.SENSOR, Platform.SWITCH]
PAIRING_SECONDS = 120


APPLE_TYPES = {0x02: "iBeacon", 0x05: "iPhone / Mac (AirDrop)", 0x07: "Słuchawki AirPods / Beats",
               0x09: "Apple TV / AirPlay", 0x0A: "iPhone / iPad (AirPlay)", 0x0C: "iPhone / iPad / Mac (Apple)",
               0x0F: "iPhone (Apple)", 0x10: "iPhone / iPad / Mac / Watch (Apple)", 0x12: "AirTag / Znajdź (Apple)",
               0x13: "Apple Watch"}
UUID_KINDS = {"fe95": "Urządzenie Xiaomi (MiBeacon)", "fe2c": "Telefon Android / urządzenie Google", "fef3": "Telefon Android (Google)",
              "fd6f": "Telefon (powiadomienia o narażeniu)", "feed": "Lokalizator Tile", "fe9f": "Urządzenie Google",
              "fcd2": "Czujnik BTHome", "181a": "Czujnik temperatury", "180d": "Pulsometr / opaska sportowa",
              "fe07": "Głośnik / urządzenie Sonos", "fd5a": "Urządzenie Samsung (SmartThings)", "fd69": "Galaxy Buds / Samsung"}


def _kind(info) -> str:
    md = info.manufacturer_data or {}
    if 0x004C in md:
        raw = md[0x004C]
        return APPLE_TYPES.get(raw[0] if raw else -1, "Urządzenie Apple")
    for u in info.service_uuids or []:
        k = UUID_KINDS.get(u[4:8].lower())
        if k:
            return k
    if 0x0006 in md:
        return "Komputer z Windows (Microsoft)"
    if 0x0075 in md:
        return "Urządzenie Samsung (telefon / zegarek / TV)"
    if 0x00E0 in md:
        return "Telefon Android / urządzenie Google"
    if 0x0157 in md:
        return "Opaska Mi Band / Amazfit"
    if 0x038F in md or 0x0310 in md:
        return "Urządzenie Xiaomi"
    if 0x0171 in md:
        return "Urządzenie Amazon (Echo / Fire TV)"
    if 0x0087 in md:
        return "Zegarek Garmin"
    if 0x027D in md:
        return "Urządzenie Huawei"
    if md:
        mid = next(iter(md))
        return f"{MANUFACTURERS.get(mid, 'Nieznany producent')} – urządzenie Bluetooth"
    return "Nieznane urządzenie Bluetooth"


class ParowanieCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Co kilka sekund zbiera wykryte urządzenia i to, co słychać przez Bluetooth."""

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=timedelta(seconds=SCAN_INTERVAL))
        self._names: dict[str, str] = {}
        self.pairing_until = None
        self.attempted: set[str] = set()
        self.added: list[str] = []
        self.target: str | None = None
        self.last_result: dict[str, Any] = {}
        self.store = Store(hass, 1, f"{DOMAIN}_nazwy")
        self.aliases: dict[str, str] = {}
        # prawdziwe nazwy odczytane z urządzeń (GATT "Device Name" 0x2A00)
        self.gatt_store = Store(hass, 1, f"{DOMAIN}_gatt")
        self.gatt_names: dict[str, str] = {}
        self._gatt_tried: dict[str, float] = {}
        self._gatt_task = None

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
        self.target = None
        self.update_interval = timedelta(seconds=2)
        await self.async_request_refresh()

    async def stop_pairing(self) -> None:
        self.pairing_until = None
        self.update_interval = timedelta(seconds=SCAN_INTERVAL)
        await self.async_request_refresh()

    def _gatt_candidate(self, nearby: list[dict[str, Any]]) -> str | None:
        """Najbliższe urządzenie bez nazwy, którego jeszcze nie pytaliśmy."""
        now_m = time.monotonic()
        for d in nearby:
            a = d["address"].upper()
            if d["alias"] or d["original"] or a in self.gatt_names or not d["connectable"]:
                continue
            if a == "00:00:00:00:00:00" or (d["rssi"] or -200) < -90 or d["age"] > 30:
                continue
            if now_m - self._gatt_tried.get(a, -1e9) < 1800:
                continue
            return a
        return None

    async def _read_gatt_name(self, address: str) -> None:
        """Łączy się na chwilę i czyta nazwę, którą urządzenie samo o sobie podaje."""
        from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
        self._gatt_tried[address] = time.monotonic()
        dev = bluetooth.async_ble_device_from_address(self.hass, address, connectable=True)
        if dev is None:
            return
        client = None
        try:
            async with asyncio.timeout(25):
                client = await establish_connection(BleakClientWithServiceCache, dev, address, max_attempts=1)
                raw = await client.read_gatt_char("00002a00-0000-1000-8000-00805f9b34fb")
            name = bytes(raw).decode("utf-8", "ignore").strip("\x00 \t\r\n")
            if name and name.replace(":", "").upper() != address.replace(":", ""):
                self.gatt_names[address] = name
                await self.gatt_store.async_save(self.gatt_names)
                _LOGGER.debug("Nazwa %s = %s", address, name)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Nie udało się odczytać nazwy %s: %s", address, err)
        finally:
            if client is not None:
                try:
                    await client.disconnect()
                except Exception:  # noqa: BLE001
                    pass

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
        now_m = time.monotonic()
        try:
            for info in bluetooth.async_discovered_service_info(self.hass, connectable=False):
                nm = info.name or ""
                if nm.replace(":", "").replace("-", "") == info.address.replace(":", ""):
                    nm = ""
                manu = ""
                if info.manufacturer_data:
                    mid = next(iter(info.manufacturer_data))
                    manu = MANUFACTURERS.get(mid, f"0x{mid:04X}")
                alias = self.aliases.get(info.address.upper())
                kind = _kind(info)
                gname = self.gatt_names.get(info.address.upper(), "")
                nearby.append({"name": alias or nm or gname or kind, "real": nm or gname, "original": nm, "kind": kind, "alias": bool(alias), "address": info.address, "rssi": info.rssi,
                               "age": max(0, int(now_m - info.time)), "manufacturer": manu,
                               "source": info.source, "connectable": info.connectable})
        except Exception:  # noqa: BLE001
            pass
        nearby.sort(key=lambda d: -(d["rssi"] or -200))
        # w tle po kolei pytamy urządzenia bez nazwy o ich prawdziwą nazwę
        if not self.pairing and (self._gatt_task is None or self._gatt_task.done()):
            cand = self._gatt_candidate(nearby)
            if cand:
                self._gatt_task = self.hass.async_create_background_task(
                    self._read_gatt_name(cand), f"{DOMAIN}_gatt_{cand}")
        # tryb parowania (jak "permit join" w Zigbee): nowe urządzenia Bluetooth dodają się same
        # (sprzęt z sieci, np. telewizory, tylko przyciskiem „Dodaj”)
        if self.pairing_until is not None:
            if self.pairing:
                for d in found:
                    if d["flow_id"] in self.attempted or d["type"] != "Bluetooth":
                        continue
                    self.attempted.add(d["flow_id"])
                    res = await async_add_flow(self.hass, d["flow_id"], d["name"])
                    if res == "added":
                        self.added.append(d["name"])
            else:
                self.pairing_until = None
                self.update_interval = timedelta(seconds=SCAN_INTERVAL)
                if self.added:
                    msg = "Dodano: " + ", ".join(self.added)
                elif self.target:
                    msg = (f"Urządzenia **{self.target}** nie da się dodać – Home Assistant go nie obsługuje "
                           "przez Bluetooth Low Energy. Głośnik, słuchawki, telefon lub telewizor dodasz w zakładce **Głośniki i inne**. "
                           "Czujnik ustaw najpierw w tryb parowania.")
                else:
                    msg = "Nie znaleziono nowych urządzeń."
                self.last_result = {"nazwa": self.target or "", "wiadomosc": msg, "ok": bool(self.added),
                                    "czas": dt_util.utcnow().isoformat()}
                self.target = None
                persistent_notification.async_create(
                    self.hass, msg, title="🔵 Parowanie zakończone", notification_id=f"{DOMAIN}_koniec")
        return {"found": found, "nearby": nearby[:80], "pairing": self.pairing,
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
    coordinator.aliases = (await coordinator.store.async_load()) or {}
    coordinator.gatt_names = (await coordinator.gatt_store.async_load()) or {}
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    sledzenie = hass.data.get(f"{DOMAIN}_sledzenie")
    if sledzenie is None:
        sledzenie = hass.data[f"{DOMAIN}_sledzenie"] = Sledzenie(hass)
        await sledzenie.wczytaj()
    glosniki.async_setup(hass, sledzenie)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_create_background_task(hass, sledzenie.petla(hass.data[f"{DOMAIN}_glosniki"].zajety), f"{DOMAIN}_obecnosc")

    async def _dodaj(call: ServiceCall) -> None:
        await async_add_flow(hass, call.data["flow_id"])
        await coordinator.async_request_refresh()

    async def _ignoruj(call: ServiceCall) -> None:
        try:
            hass.config_entries.flow.async_abort(call.data["flow_id"])
        except Exception:  # noqa: BLE001
            pass
        await coordinator.async_request_refresh()

    await _async_register_panel(hass)
    hass.services.async_register(DOMAIN, "dodaj", _dodaj, schema=vol.Schema({vol.Required("flow_id"): str}))
    async def _sprawdz(call: ServiceCall) -> None:
        addr = call.data["address"].upper()
        coordinator.target = call.data.get("name") or addr
        try:
            bluetooth.async_rediscover_address(hass, addr)
        except Exception:  # noqa: BLE001
            pass
        await coordinator.start_pairing(40)
        coordinator.target = call.data.get("name") or addr

    async def _nazwij(call: ServiceCall) -> None:
        addr = call.data["address"].upper()
        name = (call.data.get("name") or "").strip()
        if name:
            coordinator.aliases[addr] = name
        else:
            coordinator.aliases.pop(addr, None)
        await coordinator.store.async_save(coordinator.aliases)
        await coordinator.async_request_refresh()

    hass.services.async_register(DOMAIN, "nazwij", _nazwij,
        schema=vol.Schema({vol.Required("address"): str, vol.Optional("name", default=""): str}))
    hass.services.async_register(DOMAIN, "sprawdz", _sprawdz,
        schema=vol.Schema({vol.Required("address"): str, vol.Optional("name"): str}))
    hass.services.async_register(DOMAIN, "ignoruj", _ignoruj, schema=vol.Schema({vol.Required("flow_id"): str}))
    return True


async def _async_register_panel(hass: HomeAssistant) -> None:
    from homeassistant.components import panel_custom
    from homeassistant.components.http import StaticPathConfig

    if not hass.data.get(f"{DOMAIN}_static"):
        await hass.http.async_register_static_paths(
            [StaticPathConfig("/bt_parowanie_panel", str(Path(__file__).parent / "www"), False)])
        hass.data[f"{DOMAIN}_static"] = True
    if "bluetooth-panel" not in hass.data.get("frontend_panels", {}):
        await panel_custom.async_register_panel(
            hass, webcomponent_name="bt-parowanie-panel", frontend_url_path="bluetooth-panel",
            sidebar_title="Bluetooth", sidebar_icon="mdi:bluetooth",
            module_url=f"/bt_parowanie_panel/panel.js?v={int(time.time())}", require_admin=False, config={})


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        hass.services.async_remove(DOMAIN, "dodaj")
        hass.services.async_remove(DOMAIN, "ignoruj")
        hass.services.async_remove(DOMAIN, "sprawdz")
        hass.services.async_remove(DOMAIN, "nazwij")
        from homeassistant.components import frontend
        frontend.async_remove_panel(hass, "bluetooth-panel")
    return ok
