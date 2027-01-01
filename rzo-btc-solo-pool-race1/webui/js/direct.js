(() => {
  'use strict';
  const el=id=>document.getElementById(id);
  const fmt=v=>typeof v==='number'&&Number.isFinite(v)?v.toLocaleString('de-DE',{maximumFractionDigits:2}):'–';
  const hr=v=>typeof v==='number'&&Number.isFinite(v)?`${fmt(v/1e12)} TH/s`:'–';
  const dur=v=>typeof v==='number'&&Number.isFinite(v)?`${Math.floor(v/3600)} h ${Math.floor(v%3600/60)} min`:'–';
  const metric=(label,value)=>{const a=document.createElement('div');a.className='rzo-hybrid-metric';const b=document.createElement('span');b.textContent=label;const c=document.createElement('strong');c.textContent=value;a.append(b,c);return a;};
  const get=async path=>{const r=await fetch(path,{cache:'no-store',signal:AbortSignal.timeout(6000)});if(!r.ok)throw Error('API unavailable');return r.json();};
  let busy=false;
  async function refresh(){if(busy||document.hidden||!el('hybrid-pool'))return;busy=true;
    try{const [counts,ipc]=await Promise.all([get('/api/pool/direct-connections'),get('/api/pool/direct-ipc')]);
      el('hybrid-pool-metrics').replaceChildren(metric('Aktive Miner',fmt(counts.active_workers)),metric('Aktive Stratum-V1-Sessions',fmt(counts.active_sessions)),metric('Aktive Benutzer',fmt(counts.active_users)));
      el('hybrid-status').textContent='Aktuell · '+new Date(counts.updated_at*1000).toLocaleTimeString('de-DE');
      el('hybrid-config-metrics').replaceChildren(metric('Native IPC',ipc.state==='confirmed'?'Bestätigt':'Nicht bestätigt'),metric('Templatehöhe',fmt(ipc.last_blockheight)),metric('Gebührenschwelle',fmt(ipc.template_min_gain_sat)+' Sats'),metric('Mindestintervall',fmt(ipc.template_min_interval_secs)+' s'));
      el('hybrid-config-status').textContent=ipc.state==='confirmed'?'Direkt durch Core IPC bestätigt; Gebührenregel im Kandidaten fest konfiguriert.':'Keine aktuelle IPC-Bestätigung.';
    }catch{el('hybrid-status').textContent='Aktuelle Verbindungsdaten nicht verfügbar.';el('hybrid-config-status').textContent='IPC-Status nicht verfügbar.';el('hybrid-pool-metrics').replaceChildren();el('hybrid-config-metrics').replaceChildren();}
    finally{busy=false;}}
  document.addEventListener('rzo:miner-connections',event=>{
    const body=el('hybrid-miner-rows'),status=el('hybrid-miner-status');if(!body||!status)return;
    const rows=event.detail?.rows;if(!Array.isArray(rows)){body.replaceChildren();status.textContent='Verbindungsdaten nicht verfügbar.';return;}
    body.replaceChildren(...rows.map(r=>{const tr=document.createElement('tr');for(const v of [r.worker,'SV1',dur(r.connection_uptime_secs),hr(r.hashrate_5m),fmt(r.accepted_shares),fmt(r.rejected_shares)]){const td=document.createElement('td');td.textContent=v??'–';tr.append(td);}return tr;}));
    status.textContent=fmt(rows.length)+' aktive SV1-Sessions';
    const hardware=el('hybrid-hardware-status');if(hardware)hardware.textContent='Keine direkten Hardware-Messdaten vom Pool. Hashrate stammt aus gültigen Shares.';
  });
  if(el('hybrid-pool')){refresh();setInterval(refresh,5000);document.addEventListener('visibilitychange',refresh);}
})();
