// Panel "Bluetooth" w stylu Zigbee2MQTT – parowanie, lista urządzeń, wykryte, w pobliżu.
const STYLE = `
:host{display:block;height:100%;background:var(--primary-background-color);color:var(--primary-text-color);font-family:var(--ha-font-family-body,Roboto,system-ui,sans-serif)}
.top{position:sticky;top:0;z-index:2;display:flex;align-items:center;gap:10px;padding:0 12px;height:56px;
  background:var(--app-header-background-color,#101e24);color:var(--app-header-text-color,#fff);box-shadow:0 2px 6px rgba(0,0,0,.25)}
.top h1{font-size:20px;font-weight:400;margin:0;flex:1;display:flex;align-items:center;gap:8px}
.top h1 ha-icon{--mdc-icon-size:22px}
.pair{display:flex;align-items:center;gap:8px;border:0;cursor:pointer;border-radius:22px;padding:9px 16px;font-size:14px;font-weight:600;
  background:#1976d2;color:#fff;box-shadow:0 2px 8px rgba(25,118,210,.45);transition:.2s}
.pair.on{background:linear-gradient(90deg,#1565c0,#29b6f6);animation:glow 1.4s ease-in-out infinite}
.pair .t{font-variant-numeric:tabular-nums;background:rgba(0,0,0,.25);padding:2px 8px;border-radius:10px}
@keyframes glow{50%{box-shadow:0 0 22px rgba(41,182,246,.85)}}
.wrap{max-width:1200px;margin:0 auto;padding:14px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:14px}
.stat{background:var(--card-background-color);border-radius:16px;padding:12px 14px;border:1px solid var(--divider-color);box-shadow:var(--ha-card-box-shadow,none)}
.stat b{display:block;font-size:26px;font-weight:300}.stat span{font-size:12px;color:var(--secondary-text-color);text-transform:uppercase;letter-spacing:.5px}
.tabs{display:flex;gap:4px;border-bottom:1px solid var(--divider-color);margin-bottom:12px;overflow-x:auto}
.tab{background:none;border:0;color:var(--secondary-text-color);padding:10px 14px;font-size:14px;cursor:pointer;border-bottom:3px solid transparent;white-space:nowrap}
.tab.act{color:var(--primary-color);border-bottom-color:var(--primary-color);font-weight:600}
.tab .c{background:var(--secondary-background-color);border-radius:10px;padding:1px 7px;margin-left:5px;font-size:12px}
.bar{display:flex;gap:10px;align-items:center;margin-bottom:10px}
.bar input{flex:1;background:var(--card-background-color);color:var(--primary-text-color);border:1px solid var(--divider-color);border-radius:12px;padding:9px 12px;font-size:14px;outline:none}
.card{background:var(--card-background-color);border-radius:16px;border:1px solid var(--divider-color);overflow:hidden}
table{width:100%;border-collapse:collapse;font-size:14px}
th{text-align:left;font-weight:500;font-size:12px;color:var(--secondary-text-color);text-transform:uppercase;letter-spacing:.4px;padding:10px 12px;border-bottom:1px solid var(--divider-color);background:var(--secondary-background-color)}
td{padding:10px 12px;border-bottom:1px solid var(--divider-color);vertical-align:middle}
tr:last-child td{border-bottom:0}tr:hover td{background:rgba(127,127,127,.06)}
.nm{font-weight:600}.sub{font-size:12px;color:var(--secondary-text-color)}
.mono{font-family:ui-monospace,Menlo,monospace;font-size:12px;color:var(--secondary-text-color)}
.sig{display:flex;align-items:flex-end;gap:2px;height:16px}.sig i{width:4px;border-radius:1px;background:var(--disabled-text-color,#555)}
.sig i:nth-child(1){height:5px}.sig i:nth-child(2){height:8px}.sig i:nth-child(3){height:11px}.sig i:nth-child(4){height:14px}.sig i:nth-child(5){height:16px}
.sig.g i.on{background:#43a047}.sig.y i.on{background:#fbc02d}.sig.r i.on{background:#e53935}
.pill{display:inline-block;font-size:11px;padding:2px 8px;border-radius:10px;background:var(--secondary-background-color);color:var(--secondary-text-color)}
.pill.ok{background:rgba(67,160,71,.18);color:#66bb6a}.pill.off{background:rgba(229,57,53,.15);color:#ef5350}.pill.bt{background:rgba(33,150,243,.18);color:#64b5f6}
.btn{border:0;border-radius:10px;padding:7px 12px;font-size:13px;font-weight:600;cursor:pointer;background:#1976d2;color:#fff}
.btn.sec{background:var(--secondary-background-color);color:var(--primary-text-color)}
.ren{background:none;border:0;cursor:pointer;font-size:13px;opacity:.55;padding:0 4px}.ren:hover{opacity:1}
.empty{padding:34px;text-align:center;color:var(--secondary-text-color)}
.empty ha-icon{--mdc-icon-size:46px;opacity:.5;display:block;margin:0 auto 8px}
.banner{display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:14px;margin-bottom:12px;background:rgba(33,150,243,.14);border:1px solid rgba(33,150,243,.4)}
.banner img{width:54px;height:54px}
.banner.good{background:rgba(67,160,71,.15);border-color:rgba(67,160,71,.5)}.banner.warn{background:rgba(255,152,0,.13);border-color:rgba(255,152,0,.45)}
.banner ha-icon{--mdc-icon-size:30px}.banner.good ha-icon{color:#66bb6a}.banner.warn ha-icon{color:#ffa726}
.btn{white-space:nowrap}td.wsk{padding-top:0}tr:has(+ tr > .wsk) td{border-bottom:0}.akc{display:flex;gap:6px;justify-content:flex-end}@media (max-width:700px){.akc{flex-wrap:wrap}}
.btn[disabled]{opacity:.45;cursor:default}
@media (max-width:700px){.hide-s{display:none}.top h1{font-size:17px}.pair{padding:8px 12px}}
`;

class BtParowaniePanel extends HTMLElement {
  constructor() { super(); this.attachShadow({ mode: "open" }); this._tab = "near"; this._q = ""; this._devs = []; this._last = 0; }
  set narrow(v) { this._narrow = v; }
  set hass(h) {
    this._hass = h;
    const now = Date.now();
    if (now - this._last > 30000) { this._last = now; this._loadDevices(); }
    const key = ["switch.parowanie_tryb", "sensor.parowanie_pozostalo", "sensor.parowanie_wykryte", "sensor.parowanie_w_poblizu"]
      .map(e => h.states[e]?.last_updated).join("|");
    if (key === this._key) return;
    this._key = key;
    if (!this._ren) { this._ren = true; requestAnimationFrame(() => { this._ren = false; this._render(); }); }
  }
  async _loadDevices() {
    try {
      const devs = await this._hass.callWS({ type: "config/device_registry/list" });
      this._devs = devs.filter(d => (d.connections || []).some(c => c[0] === "bluetooth") ||
        (d.identifiers || []).some(i => String(i[0]).match(/ble|bluetooth|bthome|xiaomi_ble|switchbot|govee_ble|inkbird|oralb|ruuvi|lednetwf/i)));
      this._render();
    } catch (e) { /* brak uprawnień */ }
  }
  _st(e) { return this._hass?.states?.[e]; }
  _sig(rssi) {
    if (rssi == null) return `<span class="sub">—</span>`;
    const n = rssi >= -60 ? 5 : rssi >= -70 ? 4 : rssi >= -80 ? 3 : rssi >= -90 ? 2 : 1;
    const c = n >= 4 ? "g" : n >= 3 ? "y" : "r";
    return `<div style="display:flex;align-items:center;gap:8px"><div class="sig ${c}">${[1,2,3,4,5].map(i => `<i class="${i <= n ? "on" : ""}"></i>`).join("")}</div><span class="sub">${this._esc(rssi)} dBm</span></div>`;
  }
  _ago(s) { if (s == null || isNaN(s = Math.round(Number(s)))) return "—"; if (s < 10) return "teraz"; if (s < 60) return `${s} s temu`; if (s < 3600) return `${Math.floor(s/60)} min temu`; return `${Math.floor(s/3600)} godz. temu`; }
  _esc(s) { return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  _nav(path) { history.pushState(null, "", path); window.dispatchEvent(new CustomEvent("location-changed")); }

  async _audioWs(akcja, adres) {
    if (this._auCo) return;
    this._auCo = { akcja, adres }; if (akcja !== "lista") this._auMsg = null;
    this._render();
    try {
      const r = await this._hass.callWS({ type: "bt_parowanie/audio", akcja, ...(adres ? { adres } : {}) });
      this._au = r.urzadzenia;
      if (r.tekst) this._auMsg = { ok: true, t: r.tekst };
    } catch (e) {
      this._auMsg = { ok: false, t: e?.code === "unauthorized" ? "Głośniki może dodawać tylko administrator." : e?.message || "Błąd połączenia z Home Assistantem." };
    }
    this._auCo = null; this._render();
  }
  _audio() {
    const co = this._auCo, zajete = co ? "disabled" : "", L = this._au || [], q = this._q.toLowerCase();
    const w = L.filter(d => !q || (d.nazwa + d.adres).toLowerCase().includes(q));
    const opis = { lista: "Wczytuję…", szukaj: "Szukam (ok. 15 s)…", polacz: "Łączę (do minuty)…", rozlacz: "Rozłączam…", usun: "Usuwam…", sledz: "Dodaję…", niesledz: "Usuwam…" };
    const b = (a, t, d, kl = "") => `<button class="btn ${kl}" data-au="${a}" data-adr="${this._esc(d.adres)}" ${zajete}>${t}</button>`;
    return `<div class="bar"><button class="btn" data-au="szukaj" ${zajete}>🔍 Szukaj</button>
      <span class="sub" role="status">${co ? opis[co.akcja] : "Głośnik lub słuchawki włącz w trybie parowania i rozłącz z telefonem. Telefon widać, gdy ma otwarte ustawienia Bluetooth."}</span></div>
      ${this._auMsg ? `<div class="banner ${this._auMsg.ok ? "good" : "warn"}"><ha-icon icon="${this._auMsg.ok ? "mdi:check-circle" : "mdi:information"}"></ha-icon><div>${this._esc(this._auMsg.t)}</div></div>` : ""}
      ${w.length ? `<div class="card"><table><tr><th>Urządzenie</th><th class="hide-s">Adres</th><th class="hide-s">Sygnał</th><th>Stan</th><th></th></tr>
      ${w.map(d => `<tr><td><div class="nm">${this._esc(d.nazwa)}</div><div class="sub">${this._esc(d.rodzaj)}</div></td><td class="mono hide-s">${this._esc(d.adres)}</td><td class="hide-s">${this._sig(d.rssi)}</td>
      <td><span class="pill ${d.polaczone || d.w_domu ? "ok" : ""}">${d.sledzone ? (d.w_domu == null ? "sprawdzam…" : d.w_domu ? "w domu" : "poza domem") : d.wskazowka ? "widoczny" : d.polaczone ? "połączony" : d.sparowane ? "sparowany" : "nowy"}</span></td>
      <td><div class="akc">${d.wskazowka ? (d.sledzone ? b("niesledz", "Nie śledź", d, "sec") : d.typ === "video-display" ? `<button class="btn" data-siec>Dodaj przez sieć</button>` : b("sledz", "+ Śledź", d)) : d.polaczone ? b("rozlacz", "Rozłącz", d, "sec") : b("polacz", d.sparowane ? "Połącz" : "+ Dodaj", d)} ${d.sparowane && !d.wskazowka ? b("usun", "Usuń", d, "sec") : ""}</div></td></tr>${d.wskazowka && !d.sledzone ? `<tr><td colspan="5" class="sub wsk">${this._esc(d.wskazowka)}</td></tr>` : ""}`).join("")}</table></div>`
      : `<div class="card empty"><ha-icon icon="mdi:speaker-bluetooth"></ha-icon>${co ? opis[co.akcja] : "Nic tu jeszcze nie ma. Kliknij <b>Szukaj</b>."}</div>`}`;
  }

  _render() {
    const h = this._hass; if (!h) return;
    const sw = this._st("switch.parowanie_tryb");
    const on = sw?.state === "on";
    const rem = Number(this._st("sensor.parowanie_pozostalo")?.state || 0);
    const found = this._st("sensor.parowanie_wykryte")?.attributes?.urzadzenia || [];
    const near = this._st("sensor.parowanie_w_poblizu")?.attributes?.urzadzenia || [];
    const added = sw?.attributes?.dodane || [];
    const cel = sw?.attributes?.cel || "";
    const wynik = sw?.attributes?.wynik || "";
    const wynikOk = !!sw?.attributes?.wynik_ok;
    const wynikCzas = sw?.attributes?.wynik_czas || "";
    const wynikSwiezy = wynikCzas && (Date.now() - Date.parse(wynikCzas) < 10 * 60 * 1000);
    const byMac = {}; near.forEach(n => byMac[n.address.toUpperCase()] = n);
    const q = this._q.toLowerCase();
    const devRows = this._devs.map(d => {
      const mac = ((d.connections || []).find(c => c[0] === "bluetooth") || [])[1] || "";
      const nb = byMac[mac.toUpperCase()];
      return { id: d.id, name: d.name_by_user || d.name || mac, model: [d.manufacturer, d.model].filter(Boolean).join(" · "), mac, nb, dis: !!d.disabled_by };
    }).filter(r => !q || (r.name + r.model + r.mac).toLowerCase().includes(q));
    const nearRows = near.filter(n => !q || ((n.name || "") + (n.real || "") + (n.kind || "") + n.address + (n.manufacturer || "")).toLowerCase().includes(q));
    const tabs = [["dev", "Urządzenia", devRows.length], ["found", "Wykryte", found.length], ["near", "W pobliżu", near.length], ["audio", "🔊 Głośniki i inne", this._au ? this._au.length : "…"]];
    const mmss = `${Math.floor(rem / 60)}:${String(rem % 60).padStart(2, "0")}`;

    let body = "";
    if (this._tab === "dev") {
      body = devRows.length ? `<div class="card"><table><tr><th>#</th><th>Urządzenie</th><th class="hide-s">Adres</th><th>Sygnał</th><th class="hide-s">Ostatnio</th><th></th></tr>
        ${devRows.map((r, i) => `<tr><td class="sub">${i + 1}</td><td><div class="nm">${this._esc(r.name)}</div><div class="sub">${this._esc(r.model || "Bluetooth")}</div></td>
        <td class="mono hide-s">${this._esc(r.mac)}</td><td>${r.nb ? this._sig(r.nb.rssi) : `<span class="pill off">poza zasięgiem</span>`}</td>
        <td class="sub hide-s">${r.nb ? this._ago(r.nb.age) : "—"}</td><td><button class="btn sec" data-open="${this._esc(r.id)}">Otwórz</button></td></tr>`).join("")}</table></div>`
        : `<div class="card empty"><ha-icon icon="mdi:bluetooth-off"></ha-icon>Brak sparowanych urządzeń Bluetooth.<br>Kliknij <b>Sparuj urządzenie</b> u góry.</div>`;
    } else if (this._tab === "found") {
      body = found.length ? `<div class="card"><table><tr><th>Urządzenie</th><th class="hide-s">Integracja</th><th>Połączenie</th><th></th></tr>
        ${found.map(f => `<tr><td class="nm">${this._esc(f.name)}</td><td class="sub hide-s">${this._esc(f.integration)}</td><td><span class="pill bt">${this._esc(f.type)}</span></td>
        <td style="text-align:right;white-space:nowrap"><button class="btn" data-add="${this._esc(f.flow_id)}">+ Dodaj</button> <button class="btn sec" data-ign="${this._esc(f.flow_id)}">Pomiń</button></td></tr>`).join("")}</table></div>`
        : `<div class="card empty"><ha-icon icon="mdi:radar"></ha-icon>Nic nie czeka na dodanie.<br>Włącz <b>Sparuj urządzenie</b> i ustaw nowy sprzęt w tryb parowania.</div>`;
    } else if (this._tab === "audio") {
      body = this._audio();
    } else {
      const known = new Set(this._devs.flatMap(d => (d.connections || []).filter(c => c[0] === "bluetooth").map(c => String(c[1]).toUpperCase())));
      body = nearRows.length ? `<div class="card"><table><tr><th>Nazwa</th><th class="hide-s">Producent</th><th class="hide-s">Adres</th><th>Sygnał</th><th class="hide-s">Widziane</th><th></th></tr>
        ${nearRows.map(n => `<tr><td><div class="nm">${this._esc(n.name || n.kind || "Urządzenie Bluetooth")} <button class="ren" title="Zmień nazwę" data-ren="${this._esc(n.address)}" data-cur="${this._esc(n.alias ? n.name : "")}">✏️</button></div>
        <div class="sub">${this._esc([n.alias && n.real ? n.real : "", n.name !== n.kind ? n.kind : "", n.connectable ? "" : "tylko rozgłaszanie"].filter(Boolean).join(" · "))}</div></td>
        <td class="sub hide-s">${this._esc(n.manufacturer || "—")}</td><td class="mono hide-s">${this._esc(n.address)}</td><td>${this._sig(n.rssi)}</td><td class="sub hide-s">${this._ago(n.age)}</td>
        <td style="text-align:right">${known.has(n.address.toUpperCase()) ? `<span class="pill ok">w domu</span>` : (on && cel && cel === (n.name || n.address) ? `<span class="pill bt">Szukam… ${mmss}</span>` : `<button class="btn" data-chk="${this._esc(n.address)}" data-nm="${this._esc(n.name || n.address)}" ${on ? "disabled" : ""}>+ Dodaj</button>`)}</td></tr>`).join("")}</table></div>`
        : `<div class="card empty"><ha-icon icon="mdi:bluetooth"></ha-icon>Nic nie słychać w pobliżu.</div>`;
    }

    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <div class="top"><span id="menu"></span><h1><ha-icon icon="mdi:bluetooth"></ha-icon>Bluetooth</h1>
        <button class="pair ${on ? "on" : ""}" id="pair"><ha-icon icon="${on ? "mdi:bluetooth-audio" : "mdi:bluetooth-connect"}"></ha-icon>
        ${on ? `Parowanie <span class="t">${mmss}</span>` : "Sparuj urządzenie"}</button></div>
      <div class="wrap">
        ${on ? `<div class="banner"><img src="/bt_parowanie_panel/radar.svg?v=2"><div><b>${cel ? `Sprawdzam: ${this._esc(cel)} – ${mmss}` : `Tryb parowania włączony – ${mmss}`}</b><div class="sub">${cel ? "Jeśli Home Assistant obsługuje to urządzenie, doda się samo. Jeśli ma tryb parowania – włącz go teraz." : "Włącz nowe urządzenie i ustaw je w tryb parowania – doda się samo."}${added.length ? ` ✅ Dodano: ${this._esc(added.join(", "))}` : ""}</div></div></div>` : ""}
        ${!on && wynik && wynikSwiezy && this._dismissed !== wynikCzas ? `<div class="banner ${wynikOk ? "good" : "warn"}"><ha-icon icon="${wynikOk ? "mdi:check-circle" : "mdi:information"}"></ha-icon><div style="flex:1"><b>${wynikOk ? "Gotowe!" : "Nie udało się dodać"}</b><div class="sub">${this._esc(wynik).replace(/\*\*/g, "")}</div></div><button class="btn sec" id="dism">OK</button></div>` : ""}
        <div class="stats">
          <div class="stat"><b>${this._devs.length}</b><span>Sparowane</span></div>
          <div class="stat"><b>${found.length}</b><span>Czeka na dodanie</span></div>
          <div class="stat"><b>${near.length}</b><span>W pobliżu</span></div>
          <div class="stat"><b>${on ? mmss : "—"}</b><span>Parowanie</span></div>
        </div>
        <div class="tabs">${tabs.map(([k, l, c]) => `<button class="tab ${this._tab === k ? "act" : ""}" data-tab="${k}">${l}<span class="c">${c}</span></button>`).join("")}</div>
        <div class="bar"><input id="q" placeholder="Szukaj (nazwa, adres, producent)…" value="${this._esc(this._q)}"></div>
        ${body}
      </div>`;

    const menu = document.createElement("ha-menu-button"); menu.hass = h; menu.narrow = this._narrow;
    this.shadowRoot.getElementById("menu").appendChild(menu);
    const sr = this.shadowRoot;
    const tb = sr.querySelector(".tabs"), ta = sr.querySelector(".tab.act");
    if (tb && ta && ta.offsetLeft + ta.offsetWidth > tb.offsetLeft + tb.clientWidth) tb.scrollLeft = ta.offsetLeft;
    sr.getElementById("pair").onclick = () => h.callService("switch", on ? "turn_off" : "turn_on", { entity_id: "switch.parowanie_tryb" });
    sr.querySelectorAll("[data-tab]").forEach(b => b.onclick = () => { this._tab = b.dataset.tab; this._render(); if (this._tab === "audio") this._audioWs("lista"); });
    sr.querySelectorAll("[data-siec]").forEach(b => b.onclick = () => this._nav("/config/integrations/dashboard"));
    sr.querySelectorAll("[data-au]").forEach(b => b.onclick = () => {
      if (b.dataset.au === "usun" && !confirm("Usunąć parowanie z tym głośnikiem?")) return;
      this._audioWs(b.dataset.au, b.dataset.adr);
    });
    sr.querySelectorAll("[data-add]").forEach(b => b.onclick = () => { b.textContent = "Dodaję…"; h.callService("bt_parowanie", "dodaj", { flow_id: b.dataset.add }).then(() => setTimeout(() => this._loadDevices(), 2500)); });
    const dm = sr.getElementById("dism"); if (dm) dm.onclick = () => { this._dismissed = wynikCzas; this._render(); };
    sr.querySelectorAll("[data-chk]").forEach(b => b.onclick = () => { b.textContent = "Szukam…"; b.disabled = true;
      h.callService("bt_parowanie", "sprawdz", { address: b.dataset.chk, name: b.dataset.nm }); window.scrollTo({ top: 0, behavior: "smooth" }); });
    sr.querySelectorAll("[data-ren]").forEach(b => b.onclick = () => {
      const v = prompt("Nazwa urządzenia (puste = automatyczna):", b.dataset.cur || "");
      if (v !== null) h.callService("bt_parowanie", "nazwij", { address: b.dataset.ren, name: v });
    });
    sr.querySelectorAll("[data-ign]").forEach(b => b.onclick = () => h.callService("bt_parowanie", "ignoruj", { flow_id: b.dataset.ign }));
    sr.querySelectorAll("[data-open]").forEach(b => b.onclick = () => this._nav(`/config/devices/device/${b.dataset.open}`));
    const inp = sr.getElementById("q");
    inp.oninput = () => { this._q = inp.value; clearTimeout(this._qt); this._qt = setTimeout(() => { this._render(); const i2 = this.shadowRoot.getElementById("q"); i2.focus(); i2.setSelectionRange(i2.value.length, i2.value.length); }, 250); };
  }
}
if (!customElements.get("bt-parowanie-panel")) customElements.define("bt-parowanie-panel", BtParowaniePanel);
