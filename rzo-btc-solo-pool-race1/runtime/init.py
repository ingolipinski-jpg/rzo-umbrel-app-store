import os, pathlib, secrets
root=pathlib.Path('/state')
os.umask(0o077)
def directory(name):
    p=root/name
    if p.is_symlink() or (p.exists() and not p.is_dir()): raise RuntimeError('invalid state directory')
    p.mkdir(exist_ok=True)
    os.chown(p,1000,1000);os.chmod(p,0o700)
    return p
pool=directory('pool'); ui=directory('webui'); ps=directory('pool-secrets'); us=directory('ui-secrets')
def save(p,value,replace=False):
    if p.is_symlink() or (p.exists() and not p.is_file()):raise RuntimeError('invalid secret path')
    if p.exists() and not replace:return
    q=p.with_name(p.name+'.tmp-'+secrets.token_hex(8))
    with q.open('x') as f:f.write(value);f.flush();os.fsync(f.fileno())
    os.chown(q,1000,1000);os.chmod(q,0o600);os.replace(q,p)
for name in ['api-token','admin-token']:
    p=ps/name;save(p,secrets.token_hex(32));v=p.read_text().strip()
    if len(v)!=64 or any(c not in '0123456789abcdef' for c in v):raise RuntimeError('invalid API credential')
    os.chmod(p,0o600);os.chown(p,1000,1000)
save(us/'api-token',(ps/'api-token').read_text().strip(),True)
save(us/'admin-token',(ps/'admin-token').read_text().strip(),True)
user,password=os.environ['RPC_USER'],os.environ['RPC_PASS']
if not user or not password or ':' in user or any(c in user+password for c in '\r\n'):raise RuntimeError('invalid Core RPC credentials')
save(ps/'rpc-cookie',user+':'+password,True)
print('Direct IPC isolated state ready; existing pool data untouched.')
