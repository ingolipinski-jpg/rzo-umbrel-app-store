#!/usr/bin/env python3
"""Local-only fresh Bitcoin Core regtest. No mainnet network or miner access."""
import sys, pathlib, os, json, socket, struct, hashlib, subprocess, time, urllib.request, urllib.error
run=pathlib.Path(sys.argv[1]).resolve(); cli=pathlib.Path(sys.argv[2]).resolve()
assert run.name.startswith('run-') and run.parent.name=='regtest' and run.parent.parent.name=='RZO-BTC-054-IPC-20270101'
def rpc(*args,wallet=False):
    a=[str(cli),'-regtest',f'-datadir={run}/core','-rpcport=29443']
    if wallet:a+=['-rpcwallet=rzo-direct-test']
    b=subprocess.check_output(a+list(map(str,args)),text=True).strip()
    try:return json.loads(b)
    except:return b
def api(path):
    req=urllib.request.Request("http://"+os.environ.get("RZO_TEST_POOL_HOST","127.0.0.1")+":29570"+path,headers={"Authorization":"Bearer "+pathlib.Path(os.environ["RZO_TEST_API_TOKEN_FILE"]).read_text().strip()})
    with urllib.request.urlopen(req,timeout=5) as r: return json.load(r)
def ui(path):
    with urllib.request.urlopen("http://"+os.environ.get("RZO_TEST_UI_HOST","127.0.0.1")+":"+os.environ["RZO_TEST_WEBUI_PORT"]+path,timeout=5) as r: return json.load(r)
def check_ui(addr,n,status):
    d=ui("/api/my-miners?address="+addr)
    assert d["worker_count"]==n and d["active_worker_count"]==n and d["known_worker_count"]>=1,d
    assert d["workers"][0]["status"]==status,d
    assert d["session_count"]==n,d
    return d
def check_sessions(n):
    end=time.monotonic()+5
    while True:
        d=api("/api/pool/connections")
        if d["session_count"]==n: break
        if time.monotonic()>=end: raise AssertionError(d)
        time.sleep(.1)
    assert len(d["sessions"])==n and d["active_worker_count"]==n, d
    assert len({x["id"] for x in d["sessions"]})==n
    return d
def dsha(b):return hashlib.sha256(hashlib.sha256(b).digest()).digest()
def prev(p):return b''.join(bytes.fromhex(p)[i:i+4][::-1] for i in range(0,32,4))
def target(x):
    v=int(x,16);return (v&0x7fffff)*256**((v>>24)-3)
class Miner:
    def __init__(self,address,name):
        self.s=socket.create_connection((os.environ.get('RZO_TEST_POOL_HOST','127.0.0.1'),29569),timeout=10)
        self.s.settimeout(35);self.f=self.s.makefile('rb');self.id=0;self.jobs=[];self.diff=None;self.user=address+'.'+name
        x=self.call('mining.subscribe',['NerdQAxe++/regtest' if name=='miner1' else 'BitaxeGamma/regtest']);assert x.get('error') is None,x
        self.en1=x['result'][1];self.en2size=x['result'][2]
        x=self.call('mining.authorize',[self.user,'x']);assert x.get('result') is True,x
    def read(self):
        l=self.f.readline();assert l,'miner disconnected';m=json.loads(l)
        if m.get('method')=='mining.notify':self.jobs.append(m['params'])
        if m.get('method')=='mining.set_difficulty':self.diff=m['params'][0]
        return m
    def call(self,method,params):
        self.id+=1;i=self.id;self.s.sendall((json.dumps({'id':i,'method':method,'params':params})+'\n').encode())
        while True:
            x=self.read()
            if x.get('id')==i:return x
    def job(self,tip,exclude=None):
        end=time.monotonic()+35
        while time.monotonic()<end:
            while self.jobs:
                j=self.jobs.pop(0)
                if prev(j[1])[::-1].hex()==tip and j[0]!=exclude:return j
            self.read()
        raise RuntimeError('job timeout')
    def solve(self,j,tag=0):
        en2=tag.to_bytes(self.en2size,'little').hex()
        m=dsha(bytes.fromhex(j[2]+self.en1+en2+j[3]))
        for b in j[4]:m=dsha(m+bytes.fromhex(b))
        pre=struct.pack('<I',int(j[5],16))+prev(j[1])+m+struct.pack('<II',int(j[7],16),int(j[6],16))
        t=target(j[6]); share=int((0xffff*256**(0x1d-3))/float(self.diff or 1))
        t=min(t,share)
        for n in range(100000):
            h=dsha(pre+struct.pack('<I',n))
            if int.from_bytes(h,'little')<=t:return [self.user,j[0],en2,j[7],f'{n:08x}'],h[::-1].hex()
        raise RuntimeError('no regtest pow')
    def reject_test(self,j):
        en2=(99).to_bytes(self.en2size,'little').hex(); m=dsha(bytes.fromhex(j[2]+self.en1+en2+j[3]))
        for b in j[4]:m=dsha(m+bytes.fromhex(b))
        pre=struct.pack('<I',int(j[5],16))+prev(j[1])+m+struct.pack('<II',int(j[7],16),int(j[6],16))
        t=max(target(j[6]),int((0xffff*256**(0x1d-3))/float(self.diff)))
        for n in range(100000):
            if int.from_bytes(dsha(pre+struct.pack('<I',n)),'little')>t:
                r=self.call('mining.submit',[self.user,j[0],en2,j[7],f'{n:08x}']); assert r.get('result') is not True,r;print('PASS above-target share rejected',flush=True);return
        raise RuntimeError('could not construct invalid share')
    def close(self):self.f.close();self.s.close()
def check_block(m,j,payout,tag=0,txid=None):
    before=rpc('getblockcount');assert rpc('getbestblockhash')==prev(j[1])[::-1].hex()
    params,expected=m.solve(j,tag);t=time.monotonic()
    ans=m.call('mining.submit',params);elapsed=(time.monotonic()-t)*1000
    assert ans.get('result') is True,ans
    end=time.monotonic()+10
    while rpc('getblockcount')==before and time.monotonic()<end:time.sleep(.1)
    assert rpc('getblockcount')==before+1
    assert rpc('getbestblockhash')==expected
    b=rpc('getblock',expected,2)
    assert b['confirmations']>=1 and any(x['value']>0 and x['scriptPubKey'].get('address')==payout for x in b['tx'][0]['vout'])
    if txid:assert txid in [x['txid'] for x in b['tx']], 'fee tx missing from candidate'
    print('PASS native regtest block',before+1,expected,'payout',payout,'submit ack ms',round(elapsed,3),flush=True)
    return params
info=rpc('getblockchaininfo'); assert info['chain']=='regtest' and info['blocks']==101
net=rpc('getnetworkinfo');assert net['connections']==0 and net['networkactive'] is False
p1=rpc('getnewaddress',wallet=True);p2=rpc('getnewaddress',wallet=True); assert p1!=p2
m1=Miner(p1,'miner1');m2=Miner(p2,'miner2')
try:
    assert m1.en1!=m2.en1, 'duplicate extranonce'
    status=api("/api/pool/ipc-status")
    assert status["state"]=="confirmed" and status["last_blockheight"]==102 and status["source"]=="native-ipc",status
    snap=check_sessions(2)
    assert {x["worker_name"]:x.get("user_agent") for x in snap["sessions"]}=={"miner1":"NerdQAxe++/regtest","miner2":"BitaxeGamma/regtest"},snap
    devices=ui("/api/pool/connected-miners")
    assert devices["watcher_identified"]==2 and devices["fallback_identified"]==0 and devices["unknown"]==0,devices
    assert {x["type"] for x in devices["rows"]}=={"NerdQAxe++","Bitaxe Gamma"},devices
    assert ui("/api/pool/status")["statistics_complete"] is True
    print("PASS real SV1 mining.subscribe device identity, no workername fallback",flush=True)
    try:
        urllib.request.urlopen("http://"+os.environ.get("RZO_TEST_POOL_HOST","127.0.0.1")+":29570/api/pool/connections",timeout=3)
        raise AssertionError("unauthenticated API unexpectedly accessible")
    except urllib.error.HTTPError as ex: assert ex.code in (401,403),ex
    try:
        ui("/api/pool/connections");raise AssertionError("public raw connections exposed")
    except urllib.error.HTTPError as ex: assert ex.code==403,ex
    assert ui("/api/pool/direct-ipc")["state"]=="confirmed"
    btc=ui("/api/bitcoin/status"); assert btc["height"]==101 and btc["network_difficulty"]>0,btc
    system=ui("/api/system/status");assert "memory_usage_percent" in system,system
    print("PASS authenticated read-only Core and system status",flush=True)
    assert ui("/api/pool/direct-connections")["active_sessions"]==2
    assert ui("/api/pool/live-counts")["active_workers"]==2
    if os.environ.get("RZO_TEST_WIDGET_PORT"):
        with urllib.request.urlopen("http://"+os.environ.get("RZO_TEST_WIDGET_HOST","127.0.0.1")+":"+os.environ["RZO_TEST_WIDGET_PORT"]+"/api/widget/stats",timeout=8) as response:
            widget=json.load(response)
        assert widget["refresh"]=="5s",widget
        items={i["title"]:i["text"] for i in widget["items"]}
        assert items["Workers"]=="2" and items["Users"]=="2",widget
        print("PASS widget with two live miners",flush=True)
    assert check_ui(p1,1,"idle")["workers"][0]["session_started_at"]>0
    assert check_ui(p2,1,"idle")["workers"][0]["session_started_at"]>0
    assert len(ui("/api/client/"+p1)["workers"])==1
    print("PASS personal miner and compatibility client API",flush=True)
    print("PASS live IPC, authenticated API, two current SV1 sessions and WebUI idle state",flush=True)
    tip=rpc('getbestblockhash'); j1=m1.job(tip);j2=m2.job(tip)
    # A real witness-spend with >20k sat fee should trigger a same-tip update after 20s.
    pay=rpc('getnewaddress',wallet=True)
    tx=rpc('-named','sendtoaddress',f'address={pay}','amount=0.01','fee_rate=300',wallet=True)
    entry=rpc('getmempoolentry',tx);assert float(entry['fees']['base'])>.0002
    t=time.monotonic();j1new=m1.job(tip,j1[0]);j2new=m2.job(tip,j2[0])
    assert not j1new[8] and not j2new[8], 'fee update must retain old jobs'
    print('PASS fee template update',round(time.monotonic()-t,3),'sec after fee tx; same tip, not clean',flush=True)
    m1.reject_test(j1new)
    stale=check_block(m1,j1new,p1,tag=1,txid=tx)
    newtip=rpc('getbestblockhash'); j2tip=m2.job(newtip);assert j2tip[8],'tip change must clear jobs'
    rejected=m1.call('mining.submit',stale);assert rejected.get('result') is not True,rejected
    print('PASS stale/duplicate rejected',flush=True)
    check_block(m2,j2tip,p2,tag=2)
    check_ui(p2,1,"online")
    m2.close();check_sessions(1)
    off=check_ui(p2,0,"offline");assert off["workers"][0]["all_time_best_share"]>0,off
    assert ui("/api/pool/live-counts")["active_workers"]==1
    m2=Miner(p2,"miner2");check_sessions(2);check_ui(p2,1,"idle")
    status=api("/api/pool/ipc-status")
    assert status["state"]=="confirmed" and status["last_blockheight"]>=103,status
    print("PASS disconnect/reconnect current session counts",flush=True)
    print('DIRECT_IPC_REGTEST_PASS',flush=True)
finally:m1.close();m2.close()

