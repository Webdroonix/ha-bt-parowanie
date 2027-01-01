"""Obecność telefonu (albo innego urządzenia) w domu po klasycznym Bluetoothie.

Co minutę sprawdza, czy urządzenie o znanym adresie odpowiada. Nic nie paruje i niczego z niego nie czyta.
"""
from __future__ import annotations

import asyncio
import ctypes
import errno
import logging
import os
import struct
import time
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
SYGNAL_NOWE, SYGNAL_STAN = f"{DOMAIN}_sledz_nowe", f"{DOMAIN}_sledz_stan"
CO_ILE_S = 60
NIEOBECNY_PO = 4  # tyle braków odpowiedzi z rzędu...
NIEOBECNY_PO_S = 20 * 60  # ...i tyle czasu od ostatniej: gdy głośnik Bluetooth gra, telefon potrafi milczeć kilkanaście minut
JEST = {0, errno.ECONNREFUSED, errno.EACCES, errno.ECONNRESET}
NIE_MA = {errno.EHOSTDOWN, errno.ETIMEDOUT}


def odpowiada(adres: str, limit: int = 10) -> bool | None:
    """Krótkie połączenie L2CAP z usługą SDP. None = nie da się sprawdzić (np. adapter zajęty)."""
    libc = ctypes.CDLL(None, use_errno=True)
    fd = libc.socket(31, 5 | os.O_CLOEXEC, 0)  # AF_BLUETOOTH, SOCK_SEQPACKET, BTPROTO_L2CAP
    if fd < 0:
        return None
    try:
        libc.setsockopt(fd, 1, 21, struct.pack("ll", limit, 0), struct.calcsize("ll"))  # SO_SNDTIMEO
        a = struct.pack("<HH6sHBx", 31, 1, bytes.fromhex(adres.replace(":", ""))[::-1], 0, 0)  # PSM 1 = SDP
        kod = 0 if libc.connect(fd, a, len(a)) == 0 else ctypes.get_errno()
    finally:
        os.close(fd)
    if kod in JEST:
        return True
    if kod in NIE_MA:
        return False
    _LOGGER.debug("Obecność %s: %s", adres, os.strerror(kod))
    return None


class Sledzenie:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.store = Store(hass, 1, f"{DOMAIN}_sledzone")
        self.urz: dict[str, dict[str, Any]] = {}
        self.stan: dict[str, bool | None] = {}
        self.widziany: dict[str, float] = {}
        self._braki: dict[str, int] = {}
        self._budzik = asyncio.Event()

    async def wczytaj(self) -> None:
        self.urz = (await self.store.async_load()) or {}

    async def dodaj(self, adres: str, nazwa: str, rodzaj: str) -> None:
        nowe = adres not in self.urz
        self.urz[adres] = {"nazwa": nazwa, "rodzaj": rodzaj}
        await self.store.async_save(self.urz)
        if nowe:
            async_dispatcher_send(self.hass, SYGNAL_NOWE, adres)
        self._budzik.set()

    async def usun(self, adres: str) -> None:
        from homeassistant.helpers import entity_registry as er
        self.urz.pop(adres, None)
        for d in (self.stan, self._braki, self.widziany):
            d.pop(adres, None)
        await self.store.async_save(self.urz)
        rej = er.async_get(self.hass)
        if e := rej.async_get_entity_id("device_tracker", DOMAIN, f"{DOMAIN}_{adres}"):
            rej.async_remove(e)

    @callback
    def zapisz(self, adres: str, wynik: bool | None) -> None:
        if adres not in self.urz or wynik is None:
            return
        if wynik:
            self._braki[adres], self.stan[adres], self.widziany[adres] = 0, True, time.time()
        else:
            self._braki[adres] = self._braki.get(adres, 0) + 1
            if self._braki[adres] >= NIEOBECNY_PO and time.time() - self.widziany.get(adres, 0) >= NIEOBECNY_PO_S:
                self.stan[adres] = False

    async def petla(self, zajety) -> None:
        """Sprawdza po kolei; gdy trwa szukanie albo łączenie głośnika, czeka."""
        while True:
            for adres in list(self.urz):
                if zajety():
                    break
                try:
                    self.zapisz(adres, await self.hass.async_add_executor_job(odpowiada, adres))
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("Obecność %s", adres)
            async_dispatcher_send(self.hass, SYGNAL_STAN)
            self._budzik.clear()
            try:
                async with asyncio.timeout(CO_ILE_S):
                    await self._budzik.wait()
            except TimeoutError:
                pass
