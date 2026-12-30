#!/usr/bin/env python3
"""Patch only the known static AP10 WebUI assets; fail closed on unknown source."""
import hashlib
from pathlib import Path
import sys
EXPECT={'api.js':'16dc5b391772cc2531a83fce24c5543516d38bacb5f3115e98c757299d5d4704','v2.js':'96bff28e3daa3d8d8a531731a0197fb563672a5dcee0f17dd03d54bac6130915','index.html':'7e72629c8c91e4df7ff2bca0dcf101eaebb15aba203ed6700bfac987149f4e95','miner.html':'e5cceb3202757126c413093731549d80ce8f52a75c878809cdea24f931ae026a','sw.js':'f7acb28d5de4627d93432a2b7bde2fb6e7db7f8fbe01e23a42e7e86f3939c162'}

def replace(s,old,new):
    if s.count(old)!=1:raise RuntimeError('Unexpected anchor: '+old[:100])
    return s.replace(old,new,1)
def section(s,start,end,new):
    if s.count(start)!=1 or s.count(end)!=1:raise RuntimeError('Unexpected section: '+start)
    a=s.index(start);b=s.index(end,a);return s[:a]+new+s[b:]

def patch_api(s):
    s=replace(s,'const MAX_HISTORY_POINTS = 60;','const HASH_HISTORY_RANGE = 30 * 60 * 1000;')
    s=replace(s,'const hashrateHistory = [];','let hashrateHistory = [];\nlet historyInterval = 30000;\nlet refreshInProgress = false;')
    s=section(s,'function applyServerHashrateHistory(payload)', 'async function refreshDashboard()', '''function applyServerHashrateHistory(payload) {
    const interval = RZOHashrate.rate(payload?.interval_seconds);
    historyInterval = interval && interval >= 1 ? interval * 1000 : 30000;
    hashrateHistory = RZOHashrate.history(payload?.pool, "hashrate_1m");
    lastServerHistoryFetch = Date.now();
    drawHashrateSparkline();
    updateHashrateTrend();
}

function drawHashrateSparkline() {
    const canvas = getElement("hashrate-sparkline");
    if (!canvas) return;
    const rect=canvas.getBoundingClientRect(), dpr=window.devicePixelRatio || 1;
    const w=Math.max(1,Math.round(rect.width)), h=Math.max(1,Math.round(rect.height));
    canvas.width=Math.round(w*dpr); canvas.height=Math.round(h*dpr);
    const ctx=canvas.getContext("2d");
    if(!ctx)return;
    ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);
    const end=RZOHashrate.now(),start=end-HASH_HISTORY_RANGE;
    const summary=RZOHashrate.summarize(hashrateHistory,start,end,historyInterval);
    if(!summary.points.length)return;
    const span=summary.max-summary.min||Math.max(summary.max*.05,1);
    const x=p=>(p.t-start)/(end-start)*w;
    const y=p=>h-10-(p.h-summary.min)/span*Math.max(1,h-22);
    ctx.strokeStyle="#f7931a";ctx.fillStyle="#f7931a";ctx.lineWidth=2.5;
    for(const segment of summary.segments){
        ctx.beginPath();
        segment.forEach((p,i)=>i===0?ctx.moveTo(x(p),y(p)):ctx.lineTo(x(p),y(p)));
        ctx.stroke();
        if(segment.length===1){ctx.beginPath();ctx.arc(x(segment[0]),y(segment[0]),2,0,Math.PI*2);ctx.fill();}
    }
}

function updateHashrateTrend() {
    const element=getElement("hashrate-trend");
    if(!element)return;
    element.classList.remove("is-positive","is-negative","is-neutral");
    const snap=RZOHashrate.latest();
    const current=snap?RZOHashrate.poolRate(snap.pool,"hashrate_1m"):null;
    const result=snap?RZOHashrate.trend(hashrateHistory,snap.t,current,60000,historyInterval):null;
    if(!result){element.textContent="Kein 1-Min.-Vergleich";element.classList.add("is-neutral");return;}
    const change=result.change,seconds=Math.round(result.elapsed/1000);
    const formatted=Math.abs(change).toLocaleString("de-DE",{minimumFractionDigits:1,maximumFractionDigits:1});
    element.textContent=Math.abs(change)<.05?`→ stabil · vs. vor ${seconds} s`:`${change>0?"▲":"▼"} ${formatted} % · vs. vor ${seconds} s`;
    element.classList.add(Math.abs(change)<.05?"is-neutral":change>0?"is-positive":"is-negative");
}

function renderPoolHashrates(snapshot) {
    const pool=snapshot?.pool;
    const rates={"hashrate":"hashrate_1m","hashrate-5m":"hashrate_5m","hashrate-15m":"hashrate_15m","hashrate-1h":"hashrate_1hr","hashrate-1d":"hashrate_1d","rzo-mission-hash":"hashrate_5m","rzo-chart-current":"hashrate_5m"};
    for (const [id,key] of Object.entries(rates)) setValue(id,RZOHashrate.formatRate(RZOHashrate.poolRate(pool,key)));
    updateHashrateTrend();
}
window.addEventListener("rzo:pool-status",event=>renderPoolHashrates(event.detail));

''')
    s=replace(s,'async function refreshDashboard() {\n    try {','async function refreshDashboard() {\n    if(refreshInProgress)return;\n    refreshInProgress=true;\n    try {')
    s=replace(s,'const pool = await fetchJson("/pool/status");','const pool = await RZOHashrate.status();\n        renderPoolHashrates(RZOHashrate.latest());')
    s=section(s,'        setValue("hashrate", formatHashrate(stats.hashrate_1m));','        let liveCounts = null;','')
    s=replace(s,'const history = await fetchJson(\n                    "/pool/hashrate-history"\n                );','const history = await RZOHashrate.poolHistory();')
    s=replace(s,'        addHashrateHistory(stats.hashrate_1m);','        updateHashrateTrend();')
    s=replace(s,'            false\n        );\n    }\n}\n\ndocument.addEventListener','            false\n        );\n    } finally {refreshInProgress=false;}\n}\n\ndocument.addEventListener')
    s=replace(s,'    window.setInterval(refreshDashboard, REFRESH_INTERVAL);','    window.setInterval(refreshDashboard, REFRESH_INTERVAL);\n    document.addEventListener("visibilitychange",()=>{if(!document.hidden)refreshDashboard();});')
    return s

def patch_v2(s):
    s=replace(s,'const V = "3.3.4-sovereign";','const V = "3.3.4-sovereign · Hashrate 1.3.2";')
    s=replace(s,'let serverHistoryLoaded = false;','let historyInterval=30000;\n  let historyFetched=false;\n  let lastDifficulty=0;\n  let personalLiveHash=null;')
    s=replace(s,'<span>Live Hashrate</span><strong id="rzo-mission-hash">','<span>Live Hashrate · 5 Min.</span><strong id="rzo-mission-hash">')
    s=replace(s,'<small>Serverseitiger 24/7-Verlauf</small>','<small>Serverseitige 5-Min.-Schätzwerte · 30-s-Messpunkte</small><small id="rzo-history-coverage">Verlauf wird geladen …</small>')
    s=replace(s,'<div><span>Aktuell</span><strong id="rzo-chart-current">','<div><span>Live · 5 Min.</span><strong id="rzo-chart-current">')
    s=replace(s,'<div><span>Ø</span><strong id="rzo-chart-average">','<div><span>Ø zeitgewichtet</span><strong id="rzo-chart-average">')
    s=section(s,'  function applyServerHashrateHistory(payload){','  function recordPoint(hashrate, accepted, best, blocks, difficulty, height){','''  function applyServerHashrateHistory(payload){
    const rows=isMiner?payload?.user:payload?.pool;
    if(!Array.isArray(rows))return false;
    const interval=RZOHashrate.rate(payload?.interval_seconds);
    historyInterval=interval&&interval>=1?interval*1000:30000;
    state.history=RZOHashrate.history(rows,isMiner?"hashrate":"hashrate_5m");
    historyFetched=true;
    if(state.history.length)state.records.firstSeen=state.history[0].t;
    return true;
  }

  function liveHash(){
    return isMiner?personalLiveHash:RZOHashrate.poolRate(RZOHashrate.latest()?.pool,"hashrate_5m");
  }
  function renderLiveHash(){
    const hash=liveHash();
    for(const id of ["rzo-mission-hash","rzo-chart-current"]){
      const el=$(id);if(el)el.textContent=RZOHashrate.formatRate(hash);
    }
    if(!isMiner&&$("rzo-block-time"))renderHashrateOdds(hash,lastDifficulty);
  }
  if(!isMiner)window.addEventListener("rzo:pool-status",renderLiveHash);

''')
    s=section(s,'    const now=Date.now(); const last=state.history.at(-1);','    state.records.hash=Math.max','    const now=Date.now();\n')
    s=replace(s,'state.records.hash=Math.max(number(state.records.hash),hashrate);','if(RZOHashrate.rate(hashrate)!==null)state.records.hash=Math.max(number(state.records.hash),hashrate);')
    s=section(s,'  function drawChart(range=86400000){','  function localExpectedBlocks(difficulty){','''  function drawChart(range=86400000){
    const c=$("rzo-history-chart");if(!c)return;
    const w=Math.floor(c.parentElement?.getBoundingClientRect().width||0);if(w<80)return;
    const h=300,dpr=Math.min(window.devicePixelRatio||1,2),pad={l:76,r:18,t:20,b:42};
    c.style.width=`${w}px`;c.style.height=`${h}px`;c.width=Math.floor(w*dpr);c.height=Math.floor(h*dpr);
    const ctx=c.getContext("2d");ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);
    const end=RZOHashrate.now(),start=end-range;
    const summary=RZOHashrate.summarize(state.history,start,end,historyInterval);
    const set=(id,value)=>{const el=$(id);if(el)el.textContent=value;};
    set("rzo-chart-current",RZOHashrate.formatRate(liveHash()));
    set("rzo-chart-average",RZOHashrate.formatRate(summary.mean));
    set("rzo-chart-min",RZOHashrate.formatRate(summary.min));set("rzo-chart-max",RZOHashrate.formatRate(summary.max));
    const last=summary.points.at(-1);
    const coverage=fmt(summary.coverage*100,1);
    const freshness=last&&end-last.t>historyInterval*2?" · letzte Daten verzögert":"";
    set("rzo-history-coverage",historyFetched&&last?`${coverage} % Zeitabdeckung · letzter Messpunkt ${new Date(last.t).toLocaleString("de-DE")}${freshness}`:"Keine serverseitigen Messpunkte verfügbar");
    if(!summary.points.length){
      ctx.fillStyle=getComputedStyle(document.body).color;ctx.font="13px system-ui";
      ctx.fillText("Keine Messpunkte im ausgewählten Zeitraum",pad.l,pad.t+24);return;
    }
    let min=summary.min,max=summary.max,span=max-min;
    const margin=span>0?span*.12:Math.max(max*.08,1);
    min=Math.max(0,min-margin);max+=margin;span=max-min||1;
    const plotW=w-pad.l-pad.r,plotH=h-pad.t-pad.b;
    const accent=getComputedStyle(document.documentElement).getPropertyValue("--rzo-accent").trim()||"#69d2ff",bodyColor=getComputedStyle(document.body).color;
    const x=p=>pad.l+(p.t-start)/range*plotW,y=p=>pad.t+plotH-(p.h-min)/span*plotH;
    ctx.font="11px system-ui";ctx.textBaseline="middle";
    for(let i=0;i<=4;i++){
      const gy=pad.t+plotH/4*i;ctx.beginPath();ctx.strokeStyle="rgba(148,163,184,.14)";ctx.moveTo(pad.l,gy);ctx.lineTo(w-pad.r,gy);ctx.stroke();
      ctx.fillStyle=bodyColor;ctx.globalAlpha=.62;ctx.textAlign="right";ctx.fillText(RZOHashrate.formatRate(max-span/4*i),pad.l-10,gy);ctx.globalAlpha=1;
    }
    ctx.textAlign="center";ctx.textBaseline="top";
    for(let i=0;i<=4;i++){
      const d=new Date(start+range*i/4);
      const label=range>=604800000?d.toLocaleDateString("de-DE",{day:"2-digit",month:"2-digit"}):d.toLocaleTimeString("de-DE",{hour:"2-digit",minute:"2-digit"});
      ctx.fillStyle=bodyColor;ctx.globalAlpha=.58;ctx.fillText(label,pad.l+plotW*i/4,h-pad.b+12);ctx.globalAlpha=1;
    }
    ctx.strokeStyle=accent;ctx.fillStyle=accent;ctx.lineWidth=2;ctx.lineJoin="round";ctx.lineCap="round";
    for(const segment of summary.segments){
      ctx.beginPath();segment.forEach((p,i)=>i===0?ctx.moveTo(x(p),y(p)):ctx.lineTo(x(p),y(p)));ctx.stroke();
      if(segment.length===1){ctx.beginPath();ctx.arc(x(segment[0]),y(segment[0]),2,0,Math.PI*2);ctx.fill();}
    }
    ctx.beginPath();ctx.arc(x(last),y(last),3.6,0,Math.PI*2);ctx.fill();
  }

''')
    s=replace(s,'const now=Date.now(); const last=state.history.at(-1);','const now=Date.now();') if 'const now=Date.now(); const last=state.history.at(-1);' in s else s
    # Keep odds synchronized with the same current 5-minute estimate.
    a=s.index('    if(hashrate>0&&difficulty>0){',s.index('  function renderExtras('));b=s.index('    const expected=localExpectedBlocks(difficulty);',a)
    odds=s[a:b].replace('1-Math.exp(-(hashrate*seconds)/hashes)','-Math.expm1(-(hashrate*seconds)/hashes)')
    odds=odds.replace('      $("rzo-chance-week").textContent="–";','      $("rzo-chance-week").textContent="–";\n      for(const id of ["rzo-chance-hour-detail","rzo-chance-day-detail","rzo-chance-week-detail"])$(id).textContent="Kein gültiger Hashrate-Wert";')
    s=s[:a]+'    lastDifficulty=difficulty;\n    renderHashrateOdds(isMiner?hashrate:liveHash(),difficulty);\n\n'+s[b:]
    s=replace(s,'  function renderExtras(hashrate,best,difficulty,meta={}){','  function renderHashrateOdds(hashrate,difficulty){\n'+odds+'  }\n\n  function renderExtras(hashrate,best,difficulty,meta={}){')
    s=replace(s,'$("rzo-mission-hash").textContent=hr(hashrate);','if(isMiner)personalLiveHash=RZOHashrate.rate(hashrate);\n    renderLiveHash();')
    s=replace(s,'getJson("/api/pool/status"),','isMiner?getJson("/api/pool/status"):RZOHashrate.status(),')
    s=replace(s,'            : "/api/pool/hashrate-history"\n        )','            : "/api/pool/hashrate-history"\n        )') if False else s
    s=replace(s,'        getJson(\n          isMiner && activeAddressFromPage()\n            ? `/api/pool/hashrate-history?address=${encodeURIComponent(activeAddressFromPage())}`\n            : "/api/pool/hashrate-history"\n        )','        isMiner&&activeAddressFromPage()?getJson(`/api/pool/hashrate-history?address=${encodeURIComponent(activeAddressFromPage())}`):RZOHashrate.poolHistory()')
    s=replace(s,'      let hash=number(pick(stats,["hashrate_5m","hashrate_1m"]));','      let hash=isMiner?null:RZOHashrate.poolRate(pool,"hashrate_5m");')
    s=replace(s,'hash=number(mine.hashrate_5m||mine.hashrate);','hash=RZOHashrate.rate(mine.hashrate_5m ?? mine.hashrate);')
    # No time spent in a sampling gap is counted as observed hash work.
    s=replace(s,'dt=Math.min((b.t-a.t)/1000,300),d=number(a.d||b.d||difficulty);if(d>0&&dt>0)','dt=(b.t-a.t)/1000,d=number(a.d||b.d||difficulty);if(d>0&&dt>0&&dt<=historyInterval*1.5/1000)')
    s=replace(s,'addShell();addMinerTools();','addShell();renderLiveHash();addMinerTools();')
    return s

def patch_html(s,name):
    if name=='index.html':
        s=replace(s,'<small>1 Minute</small>','<small>1 Minute · effektiver Share-Schätzwert</small>')
        s=replace(s,'<script src="js/api.js"></script>','<script src="/js/hashrate.js?v=1.3.2"></script>\n    <script src="/js/api.js?v=1.3.2"></script>')
    else:
        s=replace(s,'<script src="/js/miner.js?v=3.3.4-sovereign" defer></script>','<script src="/js/hashrate.js?v=1.3.2" defer></script>\n  <script src="/js/miner.js?v=3.3.4-sovereign" defer></script>')
    s=replace(s,'rzo-cache-reset-3.3.4-sovereign','rzo-cache-reset-1.3.2')
    return replace(s,'/js/v2.js?v=3.3.4-sovereign','/js/v2.js?v=1.3.2')
def patch(root,out,flat=False):
    out.mkdir(parents=True,exist_ok=True)
    data={}
    for name,h in EXPECT.items():
        path=root/name if flat or not name.endswith(('api.js','v2.js')) else root/'js'/name
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=h:raise RuntimeError("Unexpected baseline "+name)
        data[name]=raw.decode()
    data['api.js']=patch_api(data['api.js']);data['v2.js']=patch_v2(data['v2.js'])
    for name in ('index.html','miner.html'): data[name]=patch_html(data[name],name)
    data['sw.js']=replace(data['sw.js'],'rzo-v3.3.4-sovereign-static','rzo-v1.3.2-hashrate-static')
    data['sw.js']=replace(data['sw.js'],'"/js/v2.js?v=3.3.4-sovereign"','"/js/v2.js?v=1.3.2","/js/hashrate.js?v=1.3.2","/js/api.js?v=1.3.2"')
    for name,value in data.items(): (out/name).write_text(value,encoding='utf-8')
    (out/'hashrate.js').write_bytes((Path(__file__).parent/'hashrate.js').read_bytes())
if __name__=='__main__':patch(Path(sys.argv[1]),Path(sys.argv[2]),'--flat' in sys.argv)
