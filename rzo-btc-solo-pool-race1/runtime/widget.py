import json,urllib.request,os
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
base=os.environ.get('RZO_WIDGET_WEBUI_BASE','http://rzo-btc-solo-pool-race1_webui_1:2020')
def get(p):
    with urllib.request.urlopen(base+p,timeout=4) as r:return json.load(r)
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            if self.path!='/api/widget/stats':raise ValueError('not found')
            p=get('/api/pool/status');c=get('/api/pool/live-counts')
            h=p['downstream']['stats']['hashrate_5m']
            data={'type':'four-stats','refresh':'5s','link':'','items':[{'title':'Hashrate','text':f'{float(h)/1e12:.1f}','subtext':'TH/s'},{'title':'Users','text':str(c['active_users']),'subtext':'active'},{'title':'Workers','text':str(c['active_workers']),'subtext':'active'},{'title':'Blocks','text':str(p['block_count']),'subtext':'found'}]}
            status=200
        except Exception:
            data={'error':'unavailable'};status=503
        b=json.dumps(data).encode(); self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
ThreadingHTTPServer((os.environ.get('RZO_WIDGET_BIND','0.0.0.0'),int(os.environ.get('RZO_WIDGET_PORT','3000'))),Handler).serve_forever()
