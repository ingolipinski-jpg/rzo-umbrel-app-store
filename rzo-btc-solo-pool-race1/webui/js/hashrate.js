"use strict";
(function(root,factory){
  const api=factory();
  if(typeof module==="object"&&module.exports)module.exports=api;
  else {
    root.RZOHashrate=api;
    const c=api.client(root.fetch.bind(root),()=>Date.now(),snapshot=>{
      root.dispatchEvent(new CustomEvent("rzo:pool-status",{detail:snapshot}));
    });
    Object.assign(api,c);
  }
})(typeof window==="undefined"?globalThis:window,function(){
  const rate=v=>typeof v==="number"&&Number.isFinite(v)&&v>=0?v:null;
  function formatRate(v){
    v=rate(v); if(v===null)return "–";
    for(const [x,u] of [[1e18,"EH/s"],[1e15,"PH/s"],[1e12,"TH/s"],[1e9,"GH/s"],[1e6,"MH/s"],[1e3,"kH/s"]]){
      if(v>=x)return (v/x).toLocaleString("de-DE",{minimumFractionDigits:2,maximumFractionDigits:2})+" "+u;
    }
    return v===0?"0 H/s":v.toLocaleString("de-DE",{maximumFractionDigits:2})+" H/s";
  }
  function poolRate(pool,key){
    if(pool?.statistics_complete!==true||(pool?.persistence_ok!==true&&!(pool?.statistics_source==="direct-authenticated-pool"&&pool?.persistence_ok!==false)))return null;
    return rate(pool.downstream?.stats?.[key]);
  }
  function history(rows,key){
    const map=new Map();
    for(const row of Array.isArray(rows)?rows:[]){
      const t=rate(row?.t),h=rate(row?.[key]);
      if(t!==null&&t>0&&h!==null)map.set(t*1000,{t:t*1000,h});
    }
    return [...map.values()].sort((a,b)=>a.t-b.t);
  }
  function trend(points,t,current,period,interval){
    if(rate(current)===null||!Number.isFinite(t))return null;
    const target=t-period;
    let previous=null;
    for(const p of points){
      if(p.t>=t||Math.abs(p.t-target)>interval/2||rate(p.h)===null)continue;
      if(previous===null||Math.abs(p.t-target)<Math.abs(previous.t-target))previous=p;
    }
    if(!previous||previous.h===0)return null;
    return {change:(current-previous.h)/previous.h*100,elapsed:t-previous.t};
  }
  function summarize(points,start,end,interval){
    const selected=points.filter(p=>p.t>=start&&p.t<=end&&rate(p.h)!==null).sort((a,b)=>a.t-b.t);
    const segments=[]; let elapsed=0,integral=0,min=null,max=null;
    for(const p of selected){
      min=min===null?p.h:Math.min(min,p.h);max=max===null?p.h:Math.max(max,p.h);
      const segment=segments.at(-1),prev=segment?.at(-1),dt=prev?p.t-prev.t:0;
      if(!prev||dt<=0||dt>interval*1.5)segments.push([p]);
      else {segment.push(p);elapsed+=dt;integral+=(p.h+prev.h)/2*dt;}
    }
    return {points:selected,segments,min,max,mean:elapsed>0?integral/elapsed:null,coverage:end>start?Math.min(1,elapsed/(end-start)):0};
  }
  function client(fetcher,clock=()=>Date.now(),notify=()=>{}){
    let snapshot=null,pending=null,hist=null,historyPending=null;
    const latest=()=>snapshot&&clock()-snapshot.fetchedAt<=15000?snapshot:null;
    const now=()=>snapshot?clock()+(snapshot.t-snapshot.fetchedAt):clock();
    const status=()=>{
      if(pending)return pending;
      const t=clock();
      if(snapshot&&t-snapshot.fetchedAt<4000)return Promise.resolve(snapshot.pool);
      pending=(async()=>{
        try {
          const r=await fetcher("/api/pool/status",{cache:"no-store",headers:{Accept:"application/json"},signal:AbortSignal.timeout(6000)});
          if(!r.ok)throw Error("Pool-Status "+r.status);
          const pool=await r.json();const fetchedAt=clock(),serverTime=Date.parse(r.headers?.get("Date")||"");
          snapshot={pool,t:Number.isFinite(serverTime)?serverTime:fetchedAt,fetchedAt};
          notify(snapshot);return pool;
        }catch(e){snapshot=null;notify(null);throw e;}finally{pending=null;}
      })();
      return pending;
    };
    const poolHistory=()=>{
      if(historyPending)return historyPending;
      if(hist&&clock()-hist.fetchedAt<25000)return Promise.resolve(hist.payload);
      historyPending=(async()=>{
        try{const r=await fetcher("/api/pool/hashrate-history",{cache:"no-store",signal:AbortSignal.timeout(10000)});if(!r.ok)throw Error("History "+r.status);const payload=await r.json();if(!Array.isArray(payload?.pool))throw Error("History invalid");hist={payload,fetchedAt:clock()};return payload;}
        finally{historyPending=null;}
      })();return historyPending;
    };
    return {status,poolHistory,latest,now};
  }
  return {rate,formatRate,poolRate,history,trend,summarize,client};
});
