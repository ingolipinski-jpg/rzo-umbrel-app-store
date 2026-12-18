"use strict";
(() => {
  const el = id => document.getElementById(id);
  const fmt = n => typeof n === "number" && Number.isFinite(n) ? new Intl.NumberFormat("de-DE", {maximumFractionDigits: 2}).format(n) : "–";
  const hr = n => {
    if (typeof n !== "number" || !Number.isFinite(n) || n < 0) return "–";
    for (const [scale, unit] of [[1e15,"PH/s"],[1e12,"TH/s"],[1e9,"GH/s"],[1e6,"MH/s"],[1e3,"kH/s"],[1,"H/s"]]) {
      if (n >= scale || scale === 1) return `${fmt(n/scale)} ${unit}`;
    }
  };
  const duration = n => typeof n === "number" && Number.isFinite(n) && n >= 0 ? `${Math.floor(n/86400)} T ${Math.floor(n/3600)%24} h ${Math.floor(n/60)%60} min` : "–";
  function metric(label, value, note) {
    const card = document.createElement("div"); card.className = "rzo-hybrid-metric";
    for (const [tag, text] of [["span",label],["strong",value],["small",note]]) {
      const node = document.createElement(tag); node.textContent = text; card.append(node);
    }
    return card;
  }
  let busy = false;
  async function refresh() {
    if (!el("hybrid-pool") || busy || document.hidden) return;
    busy = true;
    try {
      const response = await fetch("/api/pool/hybrid-overview", {cache:"no-store",signal:AbortSignal.timeout(7000)});
      if (!response.ok) throw new Error("unavailable");
      const data = await response.json();
      const items = [metric("Bekannte TCP-Verbindungen",fmt(data.known_transport_count),"Mining-Transporte"),metric("Mining-Sessions",fmt(data.session_count),"SV1-Sessions + SV2-Channels")];
      for (const [key,label] of [["SV1","Stratum V1"],["SV2","Stratum V2"],["unknown","Nicht zugeordnet"]]) {
        const p = data.protocols?.[key]; if (!p || (key === "unknown" && !p.sessions)) continue;
        items.push(metric(label,fmt(p.sessions),`${fmt(p.known_transports)} bekannte TCP · ${hr(p.hashrate_5m)} effektiv`));
        if (key === "SV2") items.push(metric("SV2 nominal",hr(p.nominal_hashrate_hs),`${fmt(p.nominal_count)} Channels mit Client-Angabe`));
      }
      el("hybrid-pool-metrics").replaceChildren(...items);
      el("hybrid-status").textContent = `Aktuell · ${new Date(data.updated_at*1000).toLocaleTimeString("de-DE")} · ${fmt(data.unknown_transport_sessions)} Sessions ohne Transport-Metadaten`;
    } catch { el("hybrid-status").textContent = "Verbindungsdaten nicht verfügbar; letzte Anzeige ggf. veraltet."; }
    finally { busy = false; }
  }
  document.addEventListener("rzo:miner-connections-unavailable", () => {
    renderHardware(null);
    const status = el("hybrid-miner-status"); if (status) status.textContent = "Verbindungsdaten nicht verfügbar; letzte Anzeige ggf. veraltet.";
  });
  document.addEventListener("rzo:miner-connections", event => {
    const body = el("hybrid-miner-rows"), status = el("hybrid-miner-status"); if (!body || !status) return;
    body.replaceChildren();
    const data = event.detail;
    renderHardware(data?.hardware);
    if (!data || !Array.isArray(data.rows)) { status.textContent = "Verbindungsdaten nicht verfügbar."; return; }
    status.textContent = `${fmt(data.summary?.session_count)} Sessions · ${fmt(data.summary?.known_transport_count)} bekannte TCP-Verbindungen · ${fmt(data.summary?.unknown_transport_sessions)} ohne Transport-Metadaten`;
    for (const row of data.rows) {
      const tr = document.createElement("tr");
      const channel = row.protocol === "SV2" ? `SV2 · ${row.channel_type || "?"} #${fmt(row.channel_id)}${row.custom_work ? " · Custom" : ""}` : row.protocol === "SV1" ? "SV1" : "Unbekannt";
      for (const value of [row.worker,channel,duration(row.connection_uptime_secs),hr(row.hashrate_5m),hr(row.nominal_hashrate_hs),fmt(row.accepted_shares),fmt(row.rejected_shares)]) {
        const td = document.createElement("td"); td.textContent = value; tr.append(td);
      }
      body.append(tr);
    }
  });
  function renderHardware(data) {
    const target = el("hybrid-hardware-metrics"), status = el("hybrid-hardware-status");
    if (!target || !status) return;
    target.replaceChildren();
    if (!data || !Array.isArray(data.devices) || !data.devices.length) {
      status.textContent = "Keine aktuelle, diesem Worker zugeordnete Hardware-Telemetrie."; return;
    }
    for (const d of data.devices) {
      const val = (n,u) => typeof n === "number" && Number.isFinite(n) ? `${fmt(n)} ${u}` : "–";
      target.append(metric(`${d.worker || "Miner"} · ${d.model}`,d.status === "ok" ? hr(d.hardware_hashrate_hs) : "Nicht verfügbar",`${val(d.asic_temp_c,"°C")} ASIC · ${val(d.vr_temp_c,"°C")} VR · ${val(d.power_w,"W")} · ${val(d.efficiency_j_th,"J/TH")} · Uptime ${duration(d.uptime_secs)}`));
    }
    status.textContent = "Lokale Geräteabfragen · fehlende Felder werden nicht geschätzt.";
  }
  let telemetryBusy = false;
  async function refreshTelemetry() {
    const target = el("hybrid-telemetry-metrics"), status = el("hybrid-telemetry-status");
    if (!target || !status || telemetryBusy || document.hidden) return;
    telemetryBusy = true;
    try {
      const res = await fetch("/api/pool/hybrid-telemetry",{cache:"no-store",signal:AbortSignal.timeout(7000)});
      if (!res.ok) throw new Error("unavailable");
      const d = await res.json(), o = d.observations || {}, items = [];
      const when = e => new Date(e.at*1000).toLocaleString("de-DE");
      const sat = n => typeof n === "number" ? `${fmt(n)} sats` : "–";
      const ms = n => typeof n === "number" ? `${fmt(n)} ms` : "–";
      if (o.template) {
        const t=o.template;
        items.push(metric("Letzte publizierte Vorlage",`Block ${fmt(t.height)}`,`${t.source} · ${t.reason} · ${when(t)}`), metric("Max. Coinbase-Ertrag",sat(t.reward_sat),`Gebührenanteil: ${sat(t.fees_sat)}`),metric("Änderung zum selben Tip",sat(t.gain_sat),"Bei Tip-Wechsel keine vergleichbare Gebührenänderung"));
      }
      if (o.template_fetch) items.push(metric("Letzter Template-Abruf",ms(o.template_fetch.duration_ms),`${o.template_fetch.source} · ${when(o.template_fetch)}`));
      if (o.rpc_publish_latency) items.push(metric("MiningJob RPC bis Publikation",ms(typeof o.rpc_publish_latency.elapsed_us === "number" ? o.rpc_publish_latency.elapsed_us/1000 : null),when(o.rpc_publish_latency)));
      if (o.submission) items.push(metric("Letzte Blockeinreichung",ms(o.submission.duration_ms),`${o.submission.path} · ${o.submission.accepted ? "angenommen" : "nicht bestätigt"} · ${when(o.submission)}`));
      else items.push(metric("Blockeinreichung","Noch kein Messwert","Keine Messung ohne tatsächlichen Kandidaten"));
      target.replaceChildren(...items); status.textContent="Letzte beobachtete Ereignisse · keine periodischen Template-Wechsel";
    } catch { status.textContent="Telemetrie nicht verfügbar; letzte Anzeige ggf. veraltet."; }
    finally { telemetryBusy=false; }
  }
  let configBusy = false;
  async function refreshConfig() {
    if (!el("hybrid-config-status") || configBusy || document.hidden) return;
    configBusy = true;
    const status = el("hybrid-config-status"), authority = el("hybrid-authority");
    try {
      const response = await fetch("/api/pool/hybrid-config", {cache:"no-store",signal:AbortSignal.timeout(7000)});
      if (!response.ok) throw new Error("unavailable");
      const d = await response.json(), s = d.sv2_listener;
      const items = [metric("Template-Modus",d.template_mode_configured === "dynamic" ? "Ereignisgesteuert" : "–","Kein periodischer IPC-Job-Wechsel"),
        metric("Gebührenschwelle · gespeichert",d.template_gain_saved_sat == null ? "–" : `${fmt(d.template_gain_saved_sat)} sats`,"Persistente Einstellung"),
        metric("Gebührenschwelle · Engine gelesen",`${fmt(d.template_min_gain_sat)} sats`,"Konfigurationswert, keine Job-Bestätigung"),
        ...["Native IPC", "Template-Policy", "TDP"].map((name,i)=>metric(name+" · zuletzt gelesen",d.template_gain_observed_sat?.[i] == null ? "–" : `${fmt(d.template_gain_observed_sat[i])} sats`,"Letzter beobachteter Wert im jeweiligen Mining-Pfad")),
        metric("Native IPC-Templates",d.native_template_mode === "event-driven" ? "Ereignisgesteuert" : "–","Chain-Tip und Gebührenverbesserung"),
        metric("Max. Vorlagenalter",d.template_max_age_secs === 0 ? "Aus" : `${fmt(d.template_max_age_secs)} s`,"Kein altersbedingter Job-Wechsel"),
        metric("RPC-Notfallabfrage",`${fmt(d.rpc_fallback_interval_secs)} s`,"Nur bei fehlender nativer Template-Quelle"),
        metric("SV1 Keepalive",d.sv1_keepalive_secs === 0 ? "Aus" : `${fmt(d.sv1_keepalive_secs)} s`,"Je Mining-Verbindung"),
        metric("Native SV2",s ? `Port ${fmt(s.port)}` : d.sv2_requested ? "Nicht initialisiert" : "Aus","Listener-Startstatus"),
        metric("Job Declaration",s?.jdp_enabled ? "Aktiviert" : "Aus","JDP · benötigt IPC"),
        metric("Template Distribution",s?.tdp_enabled ? "Aktiviert" : "Aus","TDP · benötigt IPC")];
      el("hybrid-config-metrics").replaceChildren(...items);
      authority.textContent = s ? `Öffentlicher Authority-Key (SRI): ${s.authority_public_key}` : "";
      status.textContent = d.template_min_gain_live_configured ? "Gebührenschwelle live einstellbar · andere Einstellungen beim Start" : "Lesende Startkonfiguration";
      const control = el("hybrid-fee-control"); if (control) control.hidden = !d.template_min_gain_live_configured;
      const input = el("hybrid-fee-value"); if (input && !control?.open && typeof d.template_min_gain_sat === "number") input.value = String(d.template_min_gain_sat);
    } catch { status.textContent = "Konfiguration nicht verfügbar; letzte Anzeige ggf. veraltet."; }
    finally { configBusy = false; }
  }
  el("hybrid-fee-form")?.addEventListener("submit", async event => {
    event.preventDefault();
    const status = el("hybrid-fee-result"), button = event.currentTarget.querySelector("button");
    const value = Number(el("hybrid-fee-value").value), key = el("hybrid-fee-key").value.trim();
    if (!Number.isSafeInteger(value) || value < 1 || value > 2100000000000000 || !/^[0-9a-f]{64}$/.test(key)) {
      status.textContent = "Ungültiger Wert oder Admin-Schlüssel."; return;
    }
    if (location.protocol !== "https:" && !["localhost", "127.0.0.1", "[::1]"].includes(location.hostname)) {
      status.textContent = "Bitte HTTPS oder SSH-Tunnel über localhost verwenden."; return;
    }
    button.disabled = true;
    el("hybrid-fee-key").value = "";
    try {
      const res = await fetch("/api/admin/template-fee-threshold", {method:"POST", headers:{"Content-Type":"application/json","X-RZO-Admin-Key":key}, body:JSON.stringify({fee_threshold_sat:value}), cache:"no-store", signal:AbortSignal.timeout(10000)});
      if (!res.ok) throw new Error(res.status === 403 ? "Admin-Schlüssel ungültig." : "Speichern fehlgeschlagen.");
      const d = await res.json(); if (!d.saved || d.fee_threshold_sat !== value) throw new Error("Speichern nicht bestätigt.");
      status.textContent = `${fmt(value)} Sats gespeichert; warte auf Mining-Kern.`;
      for (let i=0;i<8;i++) {
        await new Promise(resolve=>setTimeout(resolve,1000));
        const check = await fetch("/api/pool/hybrid-config",{cache:"no-store",signal:AbortSignal.timeout(5000)});
        if (!check.ok) continue;
        const state = await check.json();
        if (state.template_gain_saved_sat === value && state.template_min_gain_sat === value && state.template_gain_observed_sat?.[0] === value) {
          status.textContent = `${fmt(value)} Sats gespeichert; Native IPC hat den Wert gelesen.`; break;
        }
        if (i===7) status.textContent = `${fmt(value)} Sats gespeichert; Native IPC-Übernahme noch nicht bestätigt.`;
      }
      refreshConfig();
    } catch (error) { status.textContent = error.message || "Speichern fehlgeschlagen."; }
    finally { button.disabled = false; }
  });
  if (el("hybrid-pool")) { refresh(); refreshConfig(); refreshTelemetry(); setInterval(refreshTelemetry,10000); setInterval(refresh,10000); setInterval(refreshConfig,30000); document.addEventListener("visibilitychange",()=>{refresh(); refreshConfig(); refreshTelemetry();}); }
})();
