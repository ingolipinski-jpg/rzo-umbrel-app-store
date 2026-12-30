"""Load exact patched dashboard in headless Chromium with synthetic read-only API fixtures."""
from pathlib import Path
import json,time,datetime,email.utils,sys
from playwright.sync_api import sync_playwright
ROOT=Path(sys.argv[1] if len(sys.argv)>1 else '../patched').resolve()
base_time=int(time.time())//30*30
state={'count':0,'valid':True,'fast':80e12,'stable':100e12}
rows=[{'t':base_time-300,'hashrate_1m':90e12,'hashrate_5m':110e12},
      {'t':base_time-270,'hashrate_1m':0,'hashrate_5m':0},
      {'t':base_time-90,'hashrate_1m':50e12,'hashrate_5m':70e12},
      {'t':base_time-60,'hashrate_1m':100e12,'hashrate_5m':90e12},
      {'t':base_time-30,'hashrate_1m':90e12,'hashrate_5m':100e12}]
def route(r):
    from urllib.parse import urlparse
    p=urlparse(r.request.url).path
    if p=='/':return r.fulfill(path=ROOT/'index.html',content_type='text/html')
    if p.startswith('/js/') and (ROOT/Path(p).name).is_file():return r.fulfill(path=ROOT/Path(p).name,content_type='application/javascript')
    if p=='/api/pool/status':
        state['count']+=1
        doc={'statistics_complete':state['valid'],'persistence_ok':True,'downstream':{'stats':{'hashrate_1m':state['fast'],'hashrate_5m':state['stable'],'hashrate_15m':105e12,'hashrate_1hr':106e12,'hashrate_1d':107e12,'accepted_shares':1000,'best_share':3e9,'last_share':base_time},'session_count':4,'user_count':1},'block_count':0,'uptime_secs':200}
        return r.fulfill(json=doc,headers={'date':email.utils.formatdate(base_time,usegmt=True)})
    docs={'/api/installation':{'installation_id':'01234567-89ab-cdef-0123-456789abcdef'},'/api/pool/hashrate-history':{'interval_seconds':30,'pool':rows},'/api/bitcoin/status':{'difficulty':126e12,'blocks':983000},'/api/pool/live-counts':{'active_users':1,'active_workers':4,'active_sessions':4},'/api/pool/connected-miners':{'rows':[],'working':0},'/api/pool/top-shares':{'rows':[]},'/api/pool/blocks':{'blocks':[],'block_count':0},'/api/node/diagnostics':{'ipc':{'state':'confirmed'},'stratum':{'reachable':True}},'/api/system/status':{}}
    if p.startswith('/api/'):return r.fulfill(json=docs.get(p,{}))
    if p.endswith('.css'):return r.fulfill(body="canvas {width:600px;height:300px} main{width:1000px}",content_type='text/css')
    return r.fulfill(body="",content_type="application/javascript")
with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page(viewport={'width':1400,'height':1000})
    errors=[];page.on('pageerror',lambda e: errors.append(str(e)))
    page.route('**/*',route)
    page.goto('http://rzo-fixture.test/')
    page.wait_for_function('document.getElementById("rzo-chart-min")?.innerText === "0 H/s"')
    t=lambda id: page.locator('#'+id).inner_text()
    assert t('rzo-mission-hash')==t('hashrate-5m')==t('rzo-chart-current')=='100,00 TH/s',(t('rzo-mission-hash'),t('hashrate-5m'),t('rzo-chart-current'))
    assert t('hashrate')=='80,00 TH/s'
    assert '20,0 %' in t('hashrate-trend'),t('hashrate-trend')
    assert state['count']==1,state['count']
    assert 'Zeitabdeckung' in t('rzo-history-coverage')
    print('PASS: one status request, synchronized 5m cards, independent 1m card, real zero and fixed trend')
    state.update(fast=0,stable=123.45e12)
    page.wait_for_function('document.getElementById("hashrate")?.innerText==="0 H/s"',timeout=10000)
    assert t('rzo-mission-hash')==t('hashrate-5m')==t('rzo-chart-current')=='123,45 TH/s'
    state['valid']=False
    page.wait_for_function('document.getElementById("rzo-mission-hash")?.innerText==="–"',timeout=10000)
    assert t('hashrate')==t('hashrate-5m')==t('rzo-chart-current')=='–'
    assert not errors,errors
    print('PASS: second live sample updates all views; invalid statistics produce unknown, not zero; no browser JS errors')
    browser.close()
