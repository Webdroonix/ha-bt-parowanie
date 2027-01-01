"""python3 test/test_glosniki.py – logika głośników na udawanym BlueZ i Supervisorze (bez Home Assistanta)."""
import asyncio, importlib.util, pathlib, sys, types

def modul(nazwa, **k):
    m = types.ModuleType(nazwa); m.__dict__.update(k); sys.modules[nazwa] = m; return m

class Inv(Exception): pass
ident = lambda *a, **k: (lambda f: f)
modul("voluptuous", Required=lambda x: x, Optional=lambda x: x, In=lambda x: x, Invalid=Inv)
for n in ("homeassistant", "homeassistant.helpers", "paczka"): modul(n).__path__ = []
ws = modul("homeassistant.components.websocket_api", websocket_command=ident, require_admin=lambda f: f, async_response=lambda f: f, async_register_command=lambda *a: None)
modul("homeassistant.components", websocket_api=ws); modul("homeassistant.core", HomeAssistant=object, callback=lambda f: f)
modul("aiohttp"); modul("paczka.const", DOMAIN="bt_parowanie")
modul("homeassistant.helpers.dispatcher", async_dispatcher_send=lambda *a: None)
class Store:
    def __init__(self, *a): pass
    async def async_load(self): return None
    async def async_save(self, d): pass
modul("homeassistant.helpers.storage", Store=Store)
class Rej:
    def async_get_entity_id(self, *a): return None
modul("homeassistant.helpers.entity_registry", async_get=lambda h: Rej()); sys.modules["homeassistant.helpers"].entity_registry = sys.modules["homeassistant.helpers.entity_registry"]
class Variant:
    def __init__(self, s, v): self.value = v
modul("dbus_fast", Variant=Variant, unpack_variants=lambda x: x)
def wczytaj(n):
    sp = importlib.util.spec_from_file_location("paczka." + n, pathlib.Path(__file__).parents[1] / f"custom_components/bt_parowanie/{n}.py")
    m = importlib.util.module_from_spec(sp); sys.modules["paczka." + n] = m; sp.loader.exec_module(m); return m
sl = wczytaj("sledzenie"); g = wczytaj("glosniki")

G, T = "AA:BB:CC:00:00:01", "AA:BB:CC:00:00:02"
class Bus:
    def disconnect(self): pass
class Proba(g.Glosniki):
    def __init__(self, zerwij=0, vlc=True):
        super().__init__(None, sl.Sledzenie(None)); self.log = []; self.zerwij = zerwij; self.vlc = {"version": "1", "state": "started", "audio_output": None} if vlc else {}
        self.urz = {}; self.nowe = {G: {"Address": G, "Adapter": "/h", "Alias": "Głośnik", "Icon": "audio-headset", "RSSI": -50}, T: {"Address": T, "Adapter": "/h", "Alias": "Tel", "Icon": "phone", "Class": 0x5A020C, "RSSI": -60},
            "ble": {"Address": "ble", "Adapter": "/h", "Alias": "11-22", "RSSI": -40}}
    async def _polacz_bus(self): return Bus()
    async def _wywolaj(self, bus, s, i, m, syg="", dane=None, limit=20):
        self.log.append(m); d = self.urz.get(G, {})
        if m == "GetManagedObjects": return {"/h": {g.ADAPTER: {"Powered": True}}, **{"/h/" + a[-1]: {g.DEVICE: dict(x)} for a, x in self.urz.items()}}
        if m == "StartDiscovery": self.urz.update(self.nowe)
        if m == "Pair": d["Paired"] = True
        if m == "Connect":
            if self.zerwij: self.zerwij -= 1; raise g.BladAudio("zerwane")
            d["Connected"] = True
        if m == "Disconnect": d["Connected"] = False
        if m == "RemoveDevice": self.urz.pop(G)
    async def _nadzorca(self, s, dane=None):
        if s == "/audio/info": return {"audio": {"output": [{"name": "bluez_sink.AA_BB_CC_00_00_01.a2dp_sink"}] if self.urz[G].get("Connected") else []}}
        if s.endswith("/info"): return self.vlc
        if s.endswith("/options"): self.vlc.update(dane)
        self.log.append(s); return {}

async def main():
    async def spij(_): pass
    g.asyncio = types.SimpleNamespace(**{**asyncio.__dict__, "sleep": spij}); g.SZUKAJ_S = 0.01
    x = Proba(); assert await x.lista() == []
    w = await x.szukaj(); assert [(d["nazwa"], bool(d["wskazowka"])) for d in w] == [("Głośnik", False), ("Tel", True)]; assert x.log[-2] == "StopDiscovery"
    x.urz.clear(); assert len(await x.lista()) == 2          # BlueZ zapomniał, my pamiętamy
    assert "Gotowe" in await x.polacz(G); assert "Pair" in x.log and x.vlc["audio_output"].startswith("bluez_sink.AA_BB") and "/addons/core_vlc/restart" in x.log
    assert (await x.lista())[0]["polaczone"]; x.log.clear(); await x.polacz(G); assert "Pair" not in x.log and "/addons/core_vlc/restart" not in x.log
    await x.rozlacz(G); assert not (await x.lista())[0]["polaczone"]; await x.rozlacz(G, True); assert G not in x.urz
    for a in (T, "AA:BB:CC:00:00:09"):
        try: await x.polacz(a); raise SystemExit("powinien być błąd")
        except g.BladAudio: pass
    assert not x.zajety()
    await x.sledz(T); s = x.sledzenie; w = [d for d in await x.lista() if d["adres"] == T][0]; assert w["sledzone"] and w["w_domu"] is None and w["typ"] == "phone"
    s.zapisz(T, True); assert s.stan[T]; [s.zapisz(T, False) for _ in range(3)]; s.zapisz(T, None); assert s.stan[T]; s.zapisz(T, False); assert s.stan[T]  # 4 braki, ale widziany przed chwilą
    s.widziany[T] -= 1201; s.zapisz(T, False); assert s.stan[T] is False
    s.zapisz(T, True); s.widziany[T] -= 1201; s.zapisz(T, False); assert s.stan[T]  # dawno, ale pierwszy brak
    s.zapisz(T, True); assert s.stan[T]; x._widziane.clear(); x.urz.pop(T, None); assert [d["nazwa"] for d in await x.lista() if d["sledzone"]] == ["Tel"]
    await s.usun(T); assert T not in s.urz; s.zapisz(T, True); assert T not in s.stan
    try: await x.sledz("AA:BB:CC:00:00:09"); raise SystemExit("powinien być błąd")
    except g.BladAudio: pass
    assert "Gotowe" in await Proba(zerwij=1).polacz(G); assert "zainstaluj dodatek VLC" in await Proba(vlc=False).polacz(G)
    try: await Proba(zerwij=5).polacz(G); raise SystemExit("powinien być błąd")
    except g.BladAudio: pass
    assert g.czy_audio({"Icon": "audio-headset", "Class": 0x240404}) and not g.czy_audio({"Icon": "audio-card", "Class": 0x08043C})
    assert g._adres("aa:bb:cc:00:00:01") == G
    for z in ("x", "AA:BB", "AA:BB:CC:00:00:0G", "../../etc/passwd_"):
        try: g._adres(z); raise SystemExit("powinien być błąd")
        except Inv: pass
    print("wszystkie testy przeszły")
asyncio.run(main())
