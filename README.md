<img src="images/icon.png" width="96" align="right" alt="ikona">

# 🔵 Parowanie Bluetooth – dodawanie urządzeń jednym kliknięciem

[![HACS](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz) [![Release](https://img.shields.io/github/v/release/Webdroonix/ha-bt-parowanie)](https://github.com/Webdroonix/ha-bt-parowanie/releases) [![Validate](https://github.com/Webdroonix/ha-bt-parowanie/actions/workflows/validate.yml/badge.svg)](https://github.com/Webdroonix/ha-bt-parowanie/actions/workflows/validate.yml) ![License](https://img.shields.io/github/license/Webdroonix/ha-bt-parowanie)

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Webdroonix&repository=ha-bt-parowanie&category=integration)

> ⚠️ **Wersja BETA** – działa, ale jest wciąż rozwijana. Mogą zdarzać się błędy, a wygląd i opcje mogą się zmieniać.
> *BETA – works, but is still under active development.*

![Panel Bluetooth – urządzenia w pobliżu](images/bt-w-poblizu.png)

| Tryb parowania | Na telefonie |
|---|---|
| ![Tryb parowania](images/bt-parowanie.png) | ![Telefon](images/bt-telefon.png) |

## 🛣 Plany (roadmap)
- 📱 **Telefony** – dodawanie telefonu (Android / iPhone) jako urządzenia „kto jest w domu” po Bluetooth
- 💻 **Laptopy** – wykrywanie i dodawanie laptopów (Windows / Mac)


*Bluetooth & Wi-Fi pairing for Home Assistant – add discovered devices with one tap, like on a phone. (English below)*

Home Assistant sam wykrywa wiele urządzeń (czujniki Bluetooth, sprzęt Wi-Fi), ale żeby je dodać, trzeba wejść w **Ustawienia → Urządzenia i usługi → Wykryte** i przeklikać kreator. Ta integracja robi z tego **panel jak w telefonie**: lista znalezionych urządzeń i przycisk **„Dodaj”** – reszta dzieje się sama.


## Panel w menu bocznym (jak Zigbee2MQTT)
Po instalacji w menu bocznym pojawia się **Bluetooth**: przycisk **Sparuj urządzenie** z odliczaniem, statystyki, zakładki **Urządzenia** (sparowane, z siłą sygnału i „ostatnio widziane”), **Wykryte** (Dodaj / Pomiń) i **W pobliżu** (wszystko, co słychać przez Bluetooth: producent, adres, sygnał), wyszukiwarka. Działa na telefonie i komputerze.

## 🔊 Głośniki i słuchawki (od 1.6)
![Głośniki](images/bt-glosniki.png)

1. Zainstaluj oficjalny dodatek **VLC** (Ustawienia → Dodatki → Sklep). To on odtwarza dźwięk.
2. Włącz głośnik w trybie parowania i rozłącz go z telefonem.
3. Menu boczne → **Bluetooth** → **🔊 Głośniki i inne** → **Szukaj** → **+ Dodaj**.

Integracja sama paruje głośnik, łączy go i ustawia jako wyjście dodatku VLC. W Home Assistancie gra na nim odtwarzacz `media_player` z integracji VLC: muzyka, radio i komunikaty TTS.

- Działa na **Home Assistant OS** z adapterem Bluetooth w serwerze. ESPHome Bluetooth Proxy nie przenosi dźwięku.
- Dodatek VLC gra na jednym głośniku naraz. Zmiana głośnika restartuje dodatek.
- Głośnik zajęty przez HA może nie połączyć się z telefonem. Kliknij wtedy **Rozłącz**.
- Głośniki wymagające kodu PIN nie są obsługiwane.
- Zakładka dodawania jest tylko dla administratora.

## 📱 Telefon w domu / poza domem (od 1.7)
1. Na telefonie otwórz **Ustawienia → Bluetooth** i zostaw ten ekran włączony, bo tylko wtedy telefon widać.
2. W panelu **Bluetooth → 🔊 Głośniki i inne** kliknij **Szukaj**, a przy telefonie **+ Śledź**.

Powstaje `device_tracker`, który możesz przypisać do osoby. Integracja co minutę sprawdza, czy telefon odpowiada. Nic nie paruje, niczego z niego nie czyta i nie wymaga aplikacji. „Poza domem” pojawia się po ok. 20 minutach bez odpowiedzi, bo uśpiony telefon (albo gdy gra głośnik Bluetooth) potrafi milczeć kilkanaście minut. Tak samo działa to z komputerem.

- Zasięg liczy się od serwera (ok. 10 m), więc w dużym domu telefon może wydawać się nieobecny.
- Lokalizację, baterię i powiadomienia daje dopiero aplikacja Home Assistant.
- Śledź tylko osoby, które o tym wiedzą i się zgadzają.
- **Telewizor** dodaje się przez sieć. Przycisk prowadzi do integracji.

## Co daje
| Encja | Opis |
|---|---|
| `switch.parowanie_tryb` | **Sparuj urządzenie** – jak „Permit join” w Zigbee: przez 2 minuty każde nowe urządzenie Bluetooth dodaje się samo (z odliczaniem); sprzęt z sieci, np. telewizory, dodajesz przyciskiem |
| `sensor.parowanie_pozostalo` | Ile sekund parowania zostało |
| `button.parowanie_slot_1` … `_8` | Przycisk „Dodaj” dla każdego wykrytego urządzenia (nazwa = nazwa urządzenia, niedostępny gdy pusty) |
| `sensor.parowanie_wykryte` | Ile urządzeń czeka na dodanie (+ lista w atrybucie `urzadzenia`) |
| `sensor.parowanie_w_poblizu` | Urządzenia Bluetooth słyszane w pobliżu (nazwa, adres, siła sygnału) |
| `bt_parowanie.dodaj` | Akcja: dodaj wykryte urządzenie po `flow_id` |
| `bt_parowanie.ignoruj` | Akcja: pomiń wykryte urządzenie |

Po kliknięciu „Dodaj” integracja sama przechodzi przez kreator dodawania i pokazuje powiadomienie **„✅ … zostało dodane”**. Jeśli urządzenie wymaga danych, których nie da się zgadnąć (np. klucz szyfrowania, PIN), dostaniesz powiadomienie z linkiem, gdzie to dokończyć.

## Instalacja
**HACS (repozytorium publiczne):** HACS → ⋮ → Własne repozytoria → wklej `https://github.com/Webdroonix/ha-bt-parowanie`, kategoria *Integracja* → Pobierz → restart HA.
**Ręcznie:** skopiuj `custom_components/bt_parowanie` do `/config/custom_components/` → restart HA.

Potem: **Ustawienia → Urządzenia i usługi → Dodaj integrację → „Parowanie Bluetooth”**.
Wymaga działającego Bluetooth w HA (wbudowany adapter albo ESPHome Bluetooth Proxy).

## Przykładowy panel (Bubble Card + card-mod)
Animowany radar jest wbudowany w integrację (`/bt_parowanie_panel/radar.svg`) – nic nie trzeba kopiować.
```yaml
type: vertical-stack
cards:
  - type: markdown
    content: >-
      {% set n = states('sensor.parowanie_wykryte') | int(0) %}
      <img src="/bt_parowanie_panel/radar.svg" width="90" align="left">
      {% if n > 0 %}**Znaleziono {{ n }}** – stuknij „Dodaj” poniżej{% else %}**Szukam urządzeń…**
      Włącz urządzenie i ustaw tryb parowania.{% endif %}
  - type: conditional
    conditions:
      - condition: state
        entity: button.parowanie_slot_1
        state_not: unavailable
    card:
      type: custom:bubble-card
      card_type: button
      button_type: name
      entity: button.parowanie_slot_1
      show_attribute: true
      attribute: integracja
      button_action:
        tap_action:
          action: perform-action
          perform_action: button.press
          target: {entity_id: button.parowanie_slot_1}
  # …powtórz dla slot_2 … slot_8
```
Bez Bubble Card wystarczy zwykła karta **Encje** z przyciskami `button.parowanie_slot_*`.

## Ograniczenia
- Głośniki i słuchawki działają tylko w Home Assistant OS, przez dodatek VLC (patrz wyżej).
- Zasięg Bluetooth ~10 m od serwera; dalej – ESP32 jako Bluetooth Proxy.

---

## English
Home Assistant discovers many devices on its own, but adding them means going to *Settings → Devices & services → Discovered* and clicking through a wizard. This integration turns that into a **phone-like pairing panel**: a list of discovered devices (Bluetooth and Wi-Fi) with an **“Add”** button. Pressing it walks the config flow automatically and shows a notification when done; if the device needs extra input (encryption key, PIN) you get a notification with a link to finish it.

Entities: `button.parowanie_slot_1..8`, `sensor.parowanie_wykryte`, `sensor.parowanie_w_poblizu`; actions `bt_parowanie.dodaj` / `bt_parowanie.ignoruj`.
Install via HACS custom repository (public repo) or copy `custom_components/bt_parowanie`, restart, then add the integration “Parowanie Bluetooth”.

**Speakers and headphones (1.6+).** Install the official **VLC** add-on, put the speaker in pairing mode, then open *Bluetooth → 🔊 Głośniki i inne → Szukaj (search) → + Dodaj (add)*. The integration pairs and connects the speaker and routes the VLC add-on to it, so it plays music, radio and TTS through the VLC `media_player`. Needs Home Assistant OS and a Bluetooth adapter in the server (ESPHome proxies cannot carry audio). One speaker at a time, no PIN-code devices, admin only. 

**Phone presence (1.7+).** Open Bluetooth settings on the phone, press *Szukaj*, then *+ Śledź (track)*. You get a `device_tracker` (home/away) without pairing or installing anything; away is set after about 20 minutes without a reply, because a sleeping phone or a playing Bluetooth speaker can cause long gaps. Track only people who know and agree. TVs are added over the network. The panel is in Polish.

License: MIT
