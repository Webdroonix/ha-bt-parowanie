"""Głośniki, soundbary i słuchawki (klasyczny Bluetooth) – parowanie przez BlueZ, dźwięk przez Supervisora.

Home Assistant sam obsługuje tylko Bluetooth Low Energy, dlatego ten moduł rozmawia z BlueZ po D-Bus.
Po połączeniu głośnik jest wyjściem dźwięku Home Assistant OS, a gra na nim dodatek VLC.
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .const import DOMAIN
from .sledzenie import Sledzenie

_LOGGER = logging.getLogger(__name__)
BLUEZ, ADAPTER, DEVICE = "org.bluez", "org.bluez.Adapter1", "org.bluez.Device1"
A2DP_SINK = "0000110b-0000-1000-8000-00805f9b34fb"
VLC = "core_vlc"
SZUKAJ_S = 15
PAMIETAJ_S = 300  # BlueZ zapomina nieznane urządzenia już po 30 s
RODZAJE = {"audio-headset": "Głośnik / słuchawki", "audio-headphones": "Słuchawki", "audio-card": "Głośnik / soundbar",
           "phone": "Telefon", "computer": "Komputer", "video-display": "Telewizor", "multimedia-player": "Odtwarzacz"}
# czego nie ma sensu parować z serwerem, a jak to dodać inaczej
WSKAZOWKI = {
    "phone": "Kliknij Śledź, a HA pokaże, czy telefon jest w domu. Lokalizację i baterię da aplikacja Home Assistant.",
    "computer": "Kliknij Śledź, a HA pokaże, czy komputer jest w domu. Więcej da HASS.Agent (Windows) albo aplikacja Home Assistant (Mac).",
    "video-display": "Telewizor dodaje się przez sieć: pilot, głośność i włączanie. Włącz go i kliknij Dodaj przez sieć.",
}
INNE = "Tego urządzenia nie da się sparować, ale można śledzić, czy jest w domu."


class BladAudio(Exception):
    """Komunikat dla użytkownika."""


def _po_ludzku(nazwa: str, tresc: str) -> str:
    if "AuthenticationFailed" in nazwa or "AuthenticationRejected" in nazwa or "AuthenticationCanceled" in nazwa:
        return "Urządzenie odrzuciło parowanie. Włącz w nim tryb parowania i spróbuj ponownie."
    if "ConnectionAttemptFailed" in nazwa or "page-timeout" in tresc or "NotAvailable" in nazwa or "host-down" in tresc:
        return "Urządzenie nie odpowiada. Włącz je, przysuń bliżej i rozłącz z telefonem."
    if "InProgress" in nazwa:
        return "Trwa już inne łączenie. Poczekaj chwilę."
    if "NotReady" in nazwa:
        return "Adapter Bluetooth jest wyłączony albo zawieszony."
    return f"Bluetooth: {tresc or nazwa}"


def ikona_urzadzenia(d: dict[str, Any]) -> str:
    """Ikona z BlueZ, ale telewizor (klasa audio/wideo z ekranem) to nie soundbar."""
    klasa = int(d.get("Class") or 0)
    if (klasa >> 8) & 0x1F == 4 and (klasa >> 2) & 0x3F in (0x09, 0x0B, 0x0E, 0x0F):
        return "video-display"
    return str(d.get("Icon") or "")


def czy_audio(d: dict[str, Any]) -> bool:
    ikona = ikona_urzadzenia(d)
    return ikona.startswith("audio-") or (A2DP_SINK in (d.get("UUIDs") or []) and not ikona)


class Glosniki:
    def __init__(self, hass: HomeAssistant, sledzenie: Sledzenie) -> None:
        self.hass = hass
        self.sledzenie = sledzenie
        self._blokada = asyncio.Lock()
        self._widziane: dict[str, dict[str, Any]] = {}

    # ---------------------------------------------------------------- BlueZ
    async def _polacz_bus(self):
        from dbus_fast import BusType
        from dbus_fast.aio import MessageBus
        try:
            return await MessageBus(bus_type=BusType.SYSTEM).connect()
        except Exception as err:
            raise BladAudio("Brak dostępu do Bluetootha systemu (D-Bus).") from err

    async def _wywolaj(self, bus, sciezka: str, interfejs: str, metoda: str, sygnatura: str = "", dane: list | None = None, limit: int = 20):
        from dbus_fast import Message, MessageType
        try:
            async with asyncio.timeout(limit):
                o = await bus.call(Message(destination=BLUEZ, path=sciezka, interface=interfejs, member=metoda, signature=sygnatura, body=dane or []))
        except TimeoutError as err:
            raise BladAudio("Urządzenie nie odpowiada. Włącz je, przysuń bliżej i rozłącz z telefonem.") from err
        if o.message_type == MessageType.ERROR:
            if o.error_name.endswith((".AlreadyExists", ".AlreadyConnected")):
                return None
            _LOGGER.debug("%s %s: %s %s", metoda, sciezka, o.error_name, o.body)
            raise BladAudio(_po_ludzku(o.error_name, str(o.body[0]) if o.body else ""))
        return o.body[0] if o.body else None

    async def _obiekty(self, bus) -> tuple[str, dict[str, dict[str, Any]]]:
        """Ścieżka adaptera i urządzenia klasyczne: adres → właściwości (z „sciezka”)."""
        from dbus_fast import unpack_variants
        ob = unpack_variants(await self._wywolaj(bus, "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects"))
        adaptery = sorted(s for s, i in ob.items() if i.get(ADAPTER, {}).get("Powered"))
        if not adaptery:
            raise BladAudio("Nie widzę działającego adaptera Bluetooth w serwerze.")
        # głośnik mógł zostać sparowany z innym adapterem niż pierwszy
        urz: dict[str, dict[str, Any]] = {}
        for s, i in ob.items():
            d = i.get(DEVICE)
            if d and d.get("Adapter") in adaptery and (d["Address"] not in urz or d.get("Paired")):
                urz[d["Address"]] = {**d, "sciezka": s}
        return adaptery[0], urz

    def _zapamietaj(self, urz: dict[str, dict[str, Any]], nowe: bool) -> None:
        teraz = time.monotonic()
        for a, d in urz.items():
            # bez „Class” to urządzenie Low Energy – od tego jest zakładka „W pobliżu”
            if (czy_audio(d) or d.get("Class")) and (d.get("RSSI") is not None if nowe else a in self._widziane):
                self._widziane[a] = {"nazwa": d.get("Alias") or d.get("Name") or a, "ikona": ikona_urzadzenia(d), "audio": czy_audio(d),
                                     "rssi": d.get("RSSI", self._widziane.get(a, {}).get("rssi")),
                                     "t": teraz if nowe else self._widziane[a]["t"]}
        self._widziane = {a: w for a, w in self._widziane.items() if teraz - w["t"] < PAMIETAJ_S}

    async def _nasluchuj(self, bus, adapter: str, sekundy: int, az: str | None = None) -> None:
        """Szuka klasycznych urządzeń; kończy wcześniej, gdy pojawi się adres „az”."""
        from dbus_fast import Variant
        await self._wywolaj(bus, adapter, ADAPTER, "SetDiscoveryFilter", "a{sv}", [{"Transport": Variant("s", "bredr")}])
        await self._wywolaj(bus, adapter, ADAPTER, "StartDiscovery")
        try:
            koniec = time.monotonic() + sekundy
            while time.monotonic() < koniec:
                await asyncio.sleep(2)
                urz = (await self._obiekty(bus))[1]
                self._zapamietaj(urz, True)
                if az and az in urz:
                    return
        finally:
            try:
                await self._wywolaj(bus, adapter, ADAPTER, "StopDiscovery")
            except BladAudio:
                pass

    # ------------------------------------------------------------ Supervisor
    async def _nadzorca(self, sciezka: str, dane: dict | None = None) -> dict[str, Any] | None:
        # od HA 2027.1 gniazdo bez tokena, w starszych wersjach token
        gniazdo, token = os.environ.get("SUPERVISOR_SOCKET"), os.environ.get("SUPERVISOR_TOKEN")
        if not gniazdo and not token:
            return None
        lacze = aiohttp.UnixConnector(path=gniazdo) if gniazdo else None
        try:
            async with aiohttp.ClientSession(connector=lacze, timeout=aiohttp.ClientTimeout(total=60)) as sesja, sesja.request(
                "GET" if dane is None else "POST", ("http://localhost" if gniazdo else "http://supervisor") + sciezka,
                headers={} if gniazdo else {"Authorization": f"Bearer {token}"}, json=dane) as r:
                if r.status != 200:
                    _LOGGER.debug("Supervisor %s: kod %s", sciezka, r.status)
                    return None
                return (await r.json()).get("data") or {}
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Supervisor %s: %s", sciezka, err)
            return None

    async def _ustaw_dzwiek(self, adres: str) -> str:
        """Kieruje VLC na głośnik. Zwraca zdanie dla użytkownika."""
        wyjscie = None
        for _ in range(6):  # PulseAudio potrzebuje chwili po połączeniu
            await self._nadzorca("/audio/reload", {})
            a = await self._nadzorca("/audio/info")
            if a is None:
                return "Połączono. Odtwarzanie przez dodatek działa tylko w Home Assistant OS."
            wyjscie = next((o["name"] for o in a.get("audio", {}).get("output", []) if adres.replace(":", "_") in o["name"]), None)
            if wyjscie:
                break
            await asyncio.sleep(2)
        if not wyjscie:
            return "Połączono, ale system nie zgłosił jeszcze wyjścia dźwięku. Rozłącz i połącz ponownie."
        v = await self._nadzorca(f"/addons/{VLC}/info")
        if not v or not v.get("version"):
            return "Połączono. Żeby grać, zainstaluj dodatek VLC z oficjalnego sklepu dodatków i połącz głośnik jeszcze raz."
        if v.get("audio_output") != wyjscie:
            if await self._nadzorca(f"/addons/{VLC}/options", {"audio_output": wyjscie}) is None:
                return "Połączono, ale nie udało się ustawić wyjścia w dodatku VLC. Wybierz je ręcznie w jego konfiguracji."
            if v.get("state") == "started":
                await self._nadzorca(f"/addons/{VLC}/restart", {})
        if v.get("state") != "started":
            await self._nadzorca(f"/addons/{VLC}/start", {})
        return "Gotowe! Głośnik gra przez odtwarzacz VLC."

    # ---------------------------------------------------------------- akcje
    def _wiersze(self, urz: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        w = []
        s = self.sledzenie
        for a in {*self._widziane, *s.urz, *(a for a, d in urz.items() if czy_audio(d) and d.get("Paired"))}:
            d, v = urz.get(a, {}), self._widziane.get(a, {})
            ikona, audio = ikona_urzadzenia(d) or v.get("ikona") or s.urz.get(a, {}).get("rodzaj"), czy_audio(d) if d else v.get("audio", False)
            w.append({"adres": a, "nazwa": s.urz.get(a, {}).get("nazwa") or d.get("Alias") or v.get("nazwa") or a, "typ": ikona or "", "sledzone": a in s.urz, "w_domu": s.stan.get(a), "rodzaj": RODZAJE.get(ikona, "Urządzenie audio" if audio else "Inne urządzenie"),
                      "wskazowka": "" if audio else WSKAZOWKI.get(ikona, INNE),
                      "rssi": d.get("RSSI", v.get("rssi")), "sparowane": bool(d.get("Paired")), "polaczone": bool(d.get("Connected"))})
        return sorted(w, key=lambda x: (bool(x["wskazowka"]), not x["sledzone"], not x["polaczone"], not x["sparowane"], -(x["rssi"] or -200)))

    async def lista(self) -> list[dict[str, Any]]:
        bus = await self._polacz_bus()
        try:
            _, urz = await self._obiekty(bus)
            self._zapamietaj(urz, False)
            return self._wiersze(urz)
        finally:
            bus.disconnect()

    async def szukaj(self) -> list[dict[str, Any]]:
        self._sprawdz_wolne()
        async with self._blokada:
            bus = await self._polacz_bus()
            try:
                adapter, _ = await self._obiekty(bus)
                await self._nasluchuj(bus, adapter, SZUKAJ_S)
                return self._wiersze((await self._obiekty(bus))[1])
            finally:
                bus.disconnect()

    def zajety(self) -> bool:
        return self._blokada.locked()

    def _sprawdz_wolne(self) -> None:
        if self._blokada.locked():
            raise BladAudio("Trwa już szukanie albo łączenie. Poczekaj chwilę.")

    async def polacz(self, adres: str) -> str:
        from dbus_fast import Variant
        self._sprawdz_wolne()
        async with self._blokada:
            bus = await self._polacz_bus()
            try:
                adapter, urz = await self._obiekty(bus)
                if adres not in urz:
                    await self._nasluchuj(bus, adapter, 20, adres)
                    urz = (await self._obiekty(bus))[1]
                if adres not in urz:
                    raise BladAudio("Nie widzę tego urządzenia. Włącz w nim tryb parowania i kliknij Szukaj.")
                if not czy_audio(urz[adres]):
                    raise BladAudio(WSKAZOWKI.get(ikona_urzadzenia(urz[adres]), INNE))
                s = urz[adres]["sciezka"]
                if not urz[adres].get("Paired"):
                    await self._wywolaj(bus, s, DEVICE, "Pair", limit=40)
                    await asyncio.sleep(2)
                # zaufane urządzenie łączy się samo po włączeniu
                await self._wywolaj(bus, s, "org.freedesktop.DBus.Properties", "Set", "ssv", [DEVICE, "Trusted", Variant("b", True)])
                try:
                    await self._wywolaj(bus, s, DEVICE, "Connect", limit=30)
                except BladAudio:  # część głośników rozłącza się tuż po parowaniu
                    await asyncio.sleep(3)
                    await self._wywolaj(bus, s, DEVICE, "Connect", limit=30)
            finally:
                bus.disconnect()
            return await self._ustaw_dzwiek(adres)

    async def sledz(self, adres: str) -> str:
        w = next((x for x in await self.lista() if x["adres"] == adres), None)
        if not w:
            raise BladAudio("Nie widzę już tego urządzenia. Otwórz w nim ustawienia Bluetooth i kliknij Szukaj.")
        await self.sledzenie.dodaj(adres, w["nazwa"], w["typ"])
        return f"Śledzę: {w['nazwa']}. Stan „w domu” pojawi się w ciągu minuty i możesz go przypisać do osoby."

    async def rozlacz(self, adres: str, usun: bool = False) -> str:
        self._sprawdz_wolne()
        async with self._blokada:
            bus = await self._polacz_bus()
            try:
                _, urz = await self._obiekty(bus)
                d = urz.get(adres)
                if not d or not czy_audio(d):
                    raise BladAudio("Nie ma takiego głośnika.")
                if usun:
                    await self._wywolaj(bus, d["Adapter"], ADAPTER, "RemoveDevice", "o", [d["sciezka"]])
                    self._widziane.pop(adres, None)
                    return "Usunięto parowanie."
                await self._wywolaj(bus, d["sciezka"], DEVICE, "Disconnect")
                return "Rozłączono. Możesz teraz połączyć go z telefonem."
            finally:
                bus.disconnect()


def _adres(w: Any) -> str:
    w = str(w).upper()
    if len(w) != 17 or any(len(c) != 2 or not set(c) <= set("0123456789ABCDEF") for c in w.split(":")) or w.count(":") != 5:
        raise vol.Invalid("zły adres Bluetooth")
    return w


@websocket_api.websocket_command({vol.Required("type"): "bt_parowanie/audio", vol.Required("akcja"): vol.In(["lista", "szukaj", "polacz", "rozlacz", "usun", "sledz", "niesledz"]), vol.Optional("adres"): _adres})
@websocket_api.require_admin
@websocket_api.async_response
async def _ws_audio(hass: HomeAssistant, connection, msg: dict[str, Any]) -> None:
    g: Glosniki = hass.data[f"{DOMAIN}_glosniki"]
    try:
        akcja, tekst = msg["akcja"], ""
        if akcja not in ("lista", "szukaj"):
            if "adres" not in msg:
                raise BladAudio("Brak adresu urządzenia.")
            if akcja == "sledz":
                tekst = await g.sledz(msg["adres"])
            elif akcja == "niesledz":
                await g.sledzenie.usun(msg["adres"])
                tekst = "Już nie śledzę tego urządzenia."
            else:
                tekst = await g.polacz(msg["adres"]) if akcja == "polacz" else await g.rozlacz(msg["adres"], akcja == "usun")
        connection.send_result(msg["id"], {"urzadzenia": await (g.szukaj() if akcja == "szukaj" else g.lista()), "tekst": tekst})
    except BladAudio as err:
        connection.send_error(msg["id"], "audio", str(err))
    except Exception:  # noqa: BLE001
        _LOGGER.exception("Głośniki: %s", msg.get("akcja"))
        connection.send_error(msg["id"], "audio", "Nieoczekiwany błąd. Szczegóły są w logach Home Assistanta.")


@callback
def async_setup(hass: HomeAssistant, sledzenie: Sledzenie) -> None:
    if f"{DOMAIN}_glosniki" not in hass.data:
        hass.data[f"{DOMAIN}_glosniki"] = Glosniki(hass, sledzenie)
        websocket_api.async_register_command(hass, _ws_audio)
