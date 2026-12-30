const test=require('node:test');
const assert=require('node:assert/strict');
const h=require('./hashrate.js');
test('strict numeric rates retain valid zero, not missing rate',()=>{
  assert.equal(h.rate(0),0); for(const v of [null,undefined,'',false,'0',-1,NaN,Infinity]) assert.equal(h.rate(v),null);
  assert.equal(h.formatRate(0),'0 H/s'); assert.equal(h.formatRate(null),'–');
});
test('pool 1m and 5m never substitute for each other',()=>{
  const pool={statistics_complete:true,persistence_ok:true,downstream:{stats:{hashrate_1m:90e12,hashrate_5m:100e12}}};
  assert.equal(h.poolRate(pool,'hashrate_1m'),90e12);assert.equal(h.poolRate(pool,'hashrate_5m'),100e12);
  assert.equal(h.poolRate({...pool,statistics_complete:false},'hashrate_5m'),null);
  assert.equal(h.poolRate({statistics_complete:true,persistence_ok:true,downstream:{stats:{hashrate_1m:0}}},'hashrate_5m'),null);
});
test('history zero and timestamp preserved, absent/negative dropped and duplicates resolved',()=>{
 const rows=[{t:30,hashrate_5m:9},{t:60,hashrate_5m:0},{t:90,hashrate_5m:null},{t:120,hashrate_1m:20},{t:150,hashrate_5m:2},{t:30,hashrate_5m:8},{t:180,hashrate_5m:-1}];
 assert.deepEqual(h.history(rows,'hashrate_5m'),[{t:30000,h:8},{t:60000,h:0},{t:150000,h:2}]);
});
test('fixed minute trend and no comparison across missing data',()=>{
 const p=[{t:30000,h:100},{t:60000,h:80},{t:90000,h:120}];
 assert.equal(h.trend(p,120000,100,60000,30000).change,25);
 assert.equal(h.trend(p,120000,0,60000,30000).change,-100);
 assert.equal(h.trend(p,200000,100,60000,30000),null);
 assert.equal(h.trend([{t:60000,h:0}],120000,2,60000,30000),null);
});
test('time weighted average excludes missing windows, includes true zero',()=>{
 const p=[{t:30000,h:100},{t:60000,h:0},{t:90000,h:20},{t:210000,h:50},{t:240000,h:50}];
 const s=h.summarize(p,0,270000,30000);
 assert.equal(s.min,0); assert.equal(s.max,100); assert.equal(s.mean,110/3);assert.equal(s.coverage,90000/270000);assert.equal(s.segments.length,2);
});
test('one sample is not a time weighted average',()=>{
 const s=h.summarize([{t:30000,h:0}],0,60000,30000);assert.equal(s.mean,null);assert.equal(s.min,0);assert.equal(s.coverage,0);
});
test('shared status requester coalesces overlapping calls and uses one snapshot',async()=>{
 let calls=0,now=1000;let release;
 const fetch=()=>{calls++;return new Promise(resolve=>release=()=>resolve({ok:true,headers:{get:()=>null},json:async()=>({statistics_complete:true,persistence_ok:true,downstream:{stats:{hashrate_5m:calls}}})}));};
 const client=h.client(fetch,()=>now);
 const a=client.status(),b=client.status();assert.equal(calls,1);release();assert.strictEqual(await a,await b);
 assert.equal(client.latest().pool.downstream.stats.hashrate_5m,1);
 assert.equal(await client.status(),(await a));assert.equal(calls,1);
 now+=5000;const c=client.status();assert.equal(calls,2);release();await c;assert.equal(client.latest().pool.downstream.stats.hashrate_5m,2);
});
