import base64, hashlib, json, os, pathlib, time, urllib.request
from urllib.parse import urlsplit
os.umask(0o077)
binary=pathlib.Path('/usr/local/bin/para')
expected=pathlib.Path('/opt/rzo/runtime/release.sha256').read_text().split()[0]
if hashlib.sha256(binary.read_bytes()).hexdigest()!=expected:raise SystemExit('unexpected release binary')
core=pathlib.Path('/core-ro')
if os.access(core,os.W_OK):raise SystemExit('Core mount must be read-only')
ipc=core/'node.sock'
host=os.environ['BTC_NODE_IP'];port=os.environ['BTC_RPC_PORT']
if not host or any(c in host for c in '/@?#\r\n'):raise SystemExit('invalid RPC host')
if ':' in host: hosturl='['+host+']'
else:hosturl=host
auth='Basic '+base64.b64encode(pathlib.Path('/secrets/rpc-cookie').read_bytes().strip()).decode()
endpoint=f'http://{hosturl}:{int(port)}/'
def rpc(method):
    r=urllib.request.Request(endpoint,data=json.dumps({'jsonrpc':'1.0','id':'rzo','method':method,'params':[]}).encode(),headers={'Content-Type':'application/json','Authorization':auth})
    with urllib.request.urlopen(r,timeout=8) as response:
        payload=json.load(response)
    if payload.get('error'):raise RuntimeError('Core RPC error')
    return payload['result']
for attempt in range(24):
    try:
        info=rpc('getblockchaininfo');net=rpc('getnetworkinfo')
        if net['version']//10000!=32 or info['chain']!='main':raise SystemExit('Core 32.x mainnet required')
        if not info['initialblockdownload'] and info['blocks']==info['headers'] and ipc.is_socket():break
    except Exception:pass
    time.sleep(5)
else:raise SystemExit('Core not synced, IPC unavailable, or RPC auth failed')
def secret(name):
    v=(pathlib.Path('/secrets')/name).read_text().strip()
    if len(v)!=64:raise SystemExit('missing API token')
    return v
os.environ['RZO_IPC_SOCKET']=str(ipc)
args=[str(binary),'pool','--chain','mainnet','--address','0.0.0.0','--port','42069','--high-diff-port','42068','--http-port','42070',
      '--bitcoin-data-dir',str(core),'--bitcoin-rpc-host',host,'--bitcoin-rpc-port',port,'--bitcoin-rpc-cookie-file','/secrets/rpc-cookie',
      '--data-dir','/data','--start-diff','1000','--min-diff','1000','--vardiff-period','10','--vardiff-window','300','--enonce1-size','4','--enonce2-size','8',
      '--http-api-token',secret('api-token'),'--http-admin-token',secret('admin-token')]
print('Core 32.x mainnet ready at height', info['blocks'],'; direct SV1, native IPC, no SV2.')
os.execv(str(binary),args)
