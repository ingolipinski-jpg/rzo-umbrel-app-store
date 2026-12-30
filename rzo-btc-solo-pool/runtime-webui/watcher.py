"""Passive, read-only SRI hardware identity for the RZO WebUI; no packet captures."""
import ast
import http.client
import ipaddress
import json
import logging
import pathlib
import textwrap
import re
import socket
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

CONFIG_PATH = pathlib.Path('/data/rzo-device-watcher-allowlist.json')
LOCAL_NETWORKS = tuple(ipaddress.IPv4Network(x) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))

def load_allowlist(path=CONFIG_PATH):
    """Only explicitly configured RFC1918 hosts, never subnets or external destinations."""
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size>8192:return frozenset()
        raw=json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(raw,list) or len(raw)>32:return frozenset()
        result=set()
        for value in raw:
            if not isinstance(value,str):return frozenset()
            ip=ipaddress.IPv4Address(value)
            if not any(ip in net for net in LOCAL_NETWORKS):return frozenset()
            result.add(str(ip))
        return frozenset(result)
    except (OSError,ValueError,TypeError):
        return frozenset()

MODELS=frozenset(('Avalon Q','Avalon Nano 3S','NerdQAxe++','NerdQAxe+','NerdOCTAXE','OCTAXE','Bitaxe Gamma','Nexus S1','LuckyMiner'))
LIMIT=262144
LOG=logging.getLogger('rzo.sri.device')

def _norm(x):
    return re.sub(r'[\s_-]+','',x.lower()) if isinstance(x,str) else ''

def classify_http(d):
    if not isinstance(d,dict): return None
    model=_norm(d.get('deviceModel'))
    device=d.get('device')
    if isinstance(device,dict): model=model or _norm(device.get('model'))
    exact={'nerdqaxe++':'NerdQAxe++','nerdqaxe+':'NerdQAxe+','nerdoctaxe':'NerdOCTAXE','octaxe':'OCTAXE','nexuss1':'Nexus S1','nexuss12':'Nexus S1','avalonnano3s':'Avalon Nano 3S','nano3s':'Avalon Nano 3S','avalonq':'Avalon Q','bitaxegamma':'Bitaxe Gamma','luckyminer':'LuckyMiner','luckyminerlv08pro':'LuckyMiner','lv08pro':'LuckyMiner'}
    if model in exact:return exact[model]
    asic=_norm(d.get('ASICModel')); board=str(d.get('boardVersion') or '')
    if asic=='bm1370' and board in ('601','602') and d.get('axeOSVersion')=='Unified':return 'Bitaxe Gamma'
    if asic=='bm1368' and board=='882' and d.get('asicCount')==9:return 'LuckyMiner'
    return None

def classify_cgminer(d):
    if not isinstance(d,dict):return None
    versions=d.get('VERSION')
    if not isinstance(versions,list):return None
    found=set()
    for r in versions:
        if not isinstance(r,dict):continue
        prod=_norm(r.get('PROD')); model=_norm(r.get('MODEL')); hw=_norm(r.get('HWTYPE'))
        if prod=='avalonq' and model=='q' and hw.startswith('qmm'):found.add('Avalon Q')
        if prod=='avalonnano3s' or (model=='nano3s' and hw.startswith('nmm')):found.add('Avalon Nano 3S')
    return next(iter(found)) if len(found)==1 else None

def _http(ip,path):
    conn=http.client.HTTPConnection(ip,80,timeout=2)
    try:
        conn.request('GET',path,headers={'Accept':'application/json','Connection':'close'})
        response=conn.getresponse()
        if response.status!=200: return None
        data=response.read(LIMIT+1)
        if len(data)>LIMIT:return None
        return json.loads(data)
    finally:conn.close()

def _cgminer_version(ip):
    end=time.monotonic()+3
    with socket.create_connection((ip,4028),timeout=2) as sock:
        sock.sendall(b'{"command":"version"}')
        data=bytearray()
        while len(data)<=LIMIT and time.monotonic()<end:
            sock.settimeout(max(.05,end-time.monotonic()))
            chunk=sock.recv(min(4096,LIMIT+1-len(data)))
            if not chunk:break
            data.extend(chunk)
            if b'\x00' in data:break
        if len(data)>LIMIT:return None
        return json.loads(bytes(data).split(b'\x00',1)[0])

def probe_device(ip):
    # Caller enforces an explicit allowlist before any network request.
    probes=[lambda:classify_http(_http(ip,'/api/system/info')),
            lambda:classify_cgminer(_cgminer_version(ip)),
            lambda:classify_http(_http(ip,'/api/v0/system'))]
    for p in probes:
        try:
            result=p()
            if result in MODELS:return result
        except (OSError,ValueError,TypeError,http.client.HTTPException):continue
    return None

def _identity(session):
    if not isinstance(session,dict):return None
    c=session.get('connection'); address=session.get('address');worker=session.get('worker_name');username=session.get('username');sid=session.get('id')
    if not isinstance(c,dict):return None
    if not isinstance(address,str) or not address or not isinstance(worker,str) or len(address)>200 or len(worker)>256:return None
    # Do not authenticate by display name. Actor is the actual SRI peer and session ID.
    if username != (address+'.'+worker if worker else address):return None
    ip=c.get('peer_ip');transport=c.get('transport_id');channel=c.get('channel_id');proto=c.get('protocol');up=c.get('connection_uptime_secs')
    if not isinstance(ip,str) or not isinstance(transport,str) or not transport:return None
    if type(sid) is not int or type(channel) is not int or proto not in ('SV1','SV2'):return None
    if not isinstance(up,(int,float)) or isinstance(up,bool) or not 0<=up<1e10:return None
    try:ip=str(ipaddress.IPv4Address(ip))
    except (ValueError,TypeError):return None
    return (sid,address,worker,ip,transport,channel,proto),float(up)

def connected_sessions(doc, allowed=None):
    if allowed is None:allowed=load_allowlist()
    sessions=doc.get('sessions') if isinstance(doc,dict) else None
    if not isinstance(sessions,list) or len(sessions)>1024 or doc.get('session_count')!=len(sessions) or not all(isinstance(s,dict) for s in sessions):
        raise ValueError('invalid session snapshot')
    identities=[_identity(s) for s in sessions]
    ips=Counter(s['connection'].get('peer_ip') for s in sessions if isinstance(s.get('connection'),dict))
    workers=Counter((s.get('address'),s.get('worker_name')) for s in sessions if isinstance(s.get('address'),str) and isinstance(s.get('worker_name'),str))
    return [(s,i if i is not None and i[0][3] in allowed and ips[i[0][3]]==1 and workers[(i[0][1],i[0][2])]==1 else None) for s,i in zip(sessions,identities)]

class Watcher:
    def __init__(self,fetch,probe=probe_device,clock=time.monotonic,allowed=load_allowlist):
        self.fetch,self.probe,self.clock,self.allowed=fetch,probe,clock,allowed
        self._data={};self._seen=None;self._lock=threading.Lock();self._start_lock=threading.Lock();self._thread=None
    def refresh(self):
        try:
            data=self.fetch()
            selected=[i for _,i in connected_sessions(data,self.allowed()) if i is not None]
            def safe_probe(item):
                k,up=item
                try: result=self.probe(k[3])
                except Exception: result=None
                return k,(result,up)
            with ThreadPoolExecutor(max_workers=8) as ex: verified=dict(ex.map(safe_probe,selected))
            fresh={k:v for k,v in verified.items() if isinstance(v[0],str) and v[0] in MODELS}
        except Exception:
            fresh={}
        with self._lock:self._data,self._seen=fresh,self.clock()
        return len(fresh)
    def lookup(self,session):
        parsed=_identity(session)
        if parsed is None:return None
        key,up=parsed
        if key[3] not in self.allowed():return None
        with self._lock:
            seen=self._seen; value=self._data.get(key)
        if seen is None or value is None:return None
        age=self.clock()-seen
        if age<0 or age>75:return None
        model,observed_up=value
        # Guard ID reuse after a restart. Allow bounded delay/clock jitter.
        if abs(up-observed_up-age)>25:return None
        return model
    def start(self):
        with self._start_lock:
            if self._thread is not None:return
            def run():
                while True:
                    try:self.refresh()
                    except Exception:LOG.warning('SRI device watcher refresh failed')
                    time.sleep(30)
            self._thread=threading.Thread(target=run,name='rzo-sri-device-watcher',daemon=True)
            self._thread.start()

def patch_server(src):
    if '# RZO-SRI-DEVICE-WATCHER' in src:raise ValueError('already patched')
    tree=ast.parse(src)
    def function(name):
        nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name]
        if len(nodes)!=1:raise ValueError('unexpected function '+name)
        return nodes[0]
    fn=function('_rzo_pool_connected_miners');function('backend_json');function('_rzo_device_type');main=function('main')
    start='    server = ThreadingHTTPServer((HOST, PORT), RZOHandler)'
    lines=src.splitlines(keepends=True)
    body=''.join(lines[fn.lineno-1:fn.end_lineno]); mb=''.join(lines[main.lineno-1:main.end_lineno])
    if mb.count(start)!=1 or src.count(start)!=1:
        raise ValueError('live WebUI startup shape not recognized; no patch made')
    # Exact installed 3.3.4 function supplied from the running container.
    fixture=ast.parse((pathlib.Path(__file__).resolve().parent/'fixtures/live_server_functions.py').read_text())
    reference=next(n for n in fixture.body if isinstance(n,ast.FunctionDef) and n.name==fn.name)
    if ast.dump(fn)!=ast.dump(reference):
        raise ValueError('live WebUI connected-miners function differs from verified 3.3.4; no patch made')
    start_fetch=body.index('        raw_users = backend_json(')
    start_group=body.index('        grouped = {}')
    outer_loop=body.index('        for raw_user in raw_users:')
    inner_loop=body.index('            for session in sessions:')
    end_loop=body.index('        rows = list(grouped.values())')
    loop=body[inner_loop:end_loop]
    loop=loop.replace('            for session in sessions:', '            for session, eligible in sessions:',1)
    loop_start=loop.index('                stored = agent_map.get(')
    loop_end=loop.index('                # Connected Miners',loop_start)
    loop=loop[:loop_start]+'''                device_type = _RZO_SRI_WATCHER.lookup(session) if eligible is not None else None
                if device_type is None:
                    device_type, source = _rzo_device_type("", worker)
                else:
                    source = "watcher"
'''+loop[loop_end:]
    new_body=(body[:start_fetch]+
        '        sessions = _rzo_watcher_module.connected_sessions(backend_json("/api/pool/connections"), _RZO_SRI_WATCHER.allowed())\n'+
        body[start_group:outer_loop]+textwrap.indent(textwrap.dedent(loop),'        ')+body[end_loop:])
    src=src.replace(body,new_body,1)
    src=src.replace(start,'    _RZO_SRI_WATCHER.start()\n'+start,1)
    # Load exact module outside the public document root. This is the existing WebUI's backend access.
    anchor='def _rzo_pool_connected_miners('
    if src.count(anchor)!=1:raise ValueError('function anchor ambiguous')
    init='''# RZO-SRI-DEVICE-WATCHER (no changes to the mining kernel)\nimport importlib.util as _rzo_importlib_util\n_rzo_watcher_spec = _rzo_importlib_util.spec_from_file_location("rzo_sri_device_watcher", "/opt/rzo/sri-device-watcher.py")\n_rzo_watcher_module = _rzo_importlib_util.module_from_spec(_rzo_watcher_spec)\n_rzo_watcher_spec.loader.exec_module(_rzo_watcher_module)\n_RZO_SRI_WATCHER = _rzo_watcher_module.Watcher(lambda: backend_json("/api/pool/connections"))\n\n'''
    src=src.replace(anchor,init+anchor,1)
    compile(src,'server.py','exec')
    return src
