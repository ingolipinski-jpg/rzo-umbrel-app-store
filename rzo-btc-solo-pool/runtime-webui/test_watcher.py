import unittest
import tempfile
from pathlib import Path
from watcher import load_allowlist
from watcher import Watcher as RealWatcher, classify_http, classify_cgminer, patch_server

TEST_ALLOWED=frozenset(('10.80.10.201','10.80.10.204','10.80.10.205','10.80.10.208'))

Q={'VERSION':[{'PROD':'Avalon Q','MODEL':'Q','HWTYPE':'Q_MM1v1_X1','CGMiner':'4.11.1'}]}
NERD={'deviceModel':'NerdQAxe++','ASICModel':'BM1370','asicCount':4}
GAMMA={'deviceModel':None,'ASICModel':'BM1370','boardVersion':'601','axeOSVersion':'Unified'}

def session(i,ip,worker=None,uptime=100):
    worker=worker or 'miner'+str(i)
    return {'id':i,'address':'test-address','worker_name':worker,'username':'test-address.'+worker,'connection':{'peer_ip':ip,'protocol':'SV1','transport_id':'sv1:0:'+str(i),'channel_id':i,'connection_uptime_secs':uptime},'stats':{}}

def payload(*sessions):return {'session_count':len(sessions),'sessions':list(sessions)}

def Watcher(*args, **kwargs):
    return RealWatcher(*args, allowed=lambda: TEST_ALLOWED, **kwargs)

class Tests(unittest.TestCase):
    def test_config_opt_in_and_explicit_private_addresses(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'devices.json'
            self.assertEqual(load_allowlist(path),frozenset())
            path.write_text('["10.80.10.201","172.16.0.5","192.168.0.50"]')
            self.assertEqual(load_allowlist(path),frozenset(('10.80.10.201','172.16.0.5','192.168.0.50')))
            for invalid in ('["10.80.10.201","169.254.169.254"]','["127.0.0.1"]','["10.0.0.0/8"]','["8.8.8.8"]','{"allow":["10.80.10.201"]}','bad'):
                path.write_text(invalid)
                self.assertEqual(load_allowlist(path),frozenset())
    def test_revoked_ip_invalidates_cached_recognition(self):
        a=session(1,'10.80.10.201')
        allowed=[TEST_ALLOWED]
        w=RealWatcher(lambda: payload(a),lambda _:'Avalon Q',clock=lambda:1000,allowed=lambda:allowed[0])
        w.refresh()
        self.assertEqual(w.lookup(a),'Avalon Q')
        allowed[0]=frozenset()
        self.assertIsNone(w.lookup(a))

    def test_device_models_ignore_worker_names(self):
        self.assertEqual(classify_cgminer(Q),'Avalon Q')
        self.assertEqual(classify_http(NERD),'NerdQAxe++')
        self.assertEqual(classify_http(GAMMA),'Bitaxe Gamma')
        self.assertIsNone(classify_http({'hostname':'AvalonQ','ASICModel':'fake'}))
        self.assertIsNone(classify_cgminer({'VERSION':[{'PROD':'anything'}]}))
    def test_four_live_model_bindings(self):
        rows=[session(1,'10.80.10.201'),session(2,'10.80.10.204'),session(3,'10.80.10.205'),session(4,'10.80.10.208')]
        models=dict(zip([r['connection']['peer_ip'] for r in rows],['Avalon Q','NerdQAxe++','NerdQAxe++','Bitaxe Gamma']))
        w=Watcher(lambda: payload(*rows),models.get,clock=lambda:1000)
        w.refresh()
        self.assertEqual([w.lookup(r) for r in rows],list(models.values()))
    def test_ambiguous_ip_and_worker_are_not_probed(self):
        a=session(1,'10.80.10.201'); b=session(2,'10.80.10.201'); c=session(3,'10.80.10.204','same');d=session(4,'10.80.10.205','same');e=session(5,'203.0.113.1');f=session(6,'10.80.10.210'); seen=[]
        w=Watcher(lambda:payload(a,b,c,d,e,f),lambda x: seen.append(x),clock=lambda:1000);w.refresh();self.assertEqual(seen,[])
        self.assertTrue(all(w.lookup(x) is None for x in (a,b,c,d,e,f)))
    def test_reconnect_expiry_and_failure_fail_closed(self):
        now=[1000]; a=session(1,'10.80.10.201')
        data=[payload(a)]; w=Watcher(lambda:data[0],lambda _:'Avalon Q',clock=lambda:now[0]);w.refresh();self.assertEqual(w.lookup(a),'Avalon Q')
        self.assertIsNone(w.lookup(session(2,'10.80.10.201','miner1')))
        self.assertIsNone(w.lookup(session(1,'10.80.10.204')))
        now[0]=1100;self.assertIsNone(w.lookup(a));w.refresh();self.assertEqual(w.lookup(a),'Avalon Q')
        data[0]={'session_count':2,'sessions':[a]};w.refresh();self.assertIsNone(w.lookup(a))
    def test_probe_errors_do_not_block_other_devices(self):
        a=session(1,'10.80.10.201');b=session(2,'10.80.10.204')
        def probe(ip):
            if ip.endswith('201'):raise OSError('timeout')
            return 'NerdQAxe++'
        w=Watcher(lambda:payload(a,b),probe,clock=lambda:1000);w.refresh();self.assertIsNone(w.lookup(a));self.assertEqual(w.lookup(b),'NerdQAxe++')
    def test_running_webui_334_uses_one_live_snapshot(self):
        import ast, pathlib, time, watcher as watcher_module
        src=(pathlib.Path(__file__).parent/'fixtures/live_server_functions.py').read_text()
        patched=patch_server(src)
        # Execute only the patched public endpoint and original device classifier.
        tree=ast.parse(patched)
        wanted={'_rzo_pool_connected_miners','_rzo_device_type'}
        nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in wanted]
        rows=[session(1,'10.80.10.201','NerdQAxe'),session(2,'10.80.10.204','AvalonQ')]
        rows[0]['stats']={'hashrate_5m':100,'best_share':30}
        rows[1]['stats']={'hashrate_5m':10,'best_share':20}
        snapshot=payload(*rows)
        def backend(path):
            if path!='/api/pool/connections':raise AssertionError(path)
            return snapshot
        watcher=Watcher(lambda:snapshot,{'10.80.10.201':'Avalon Q','10.80.10.204':'NerdQAxe++'}.get,clock=lambda:1000)
        watcher.refresh()
        g={'Any':object,'backend_json':backend,'_RZO_SRI_WATCHER':watcher,'_rzo_watcher_module':watcher_module,'_rzo_public_cached':lambda _,build:build(),'_rzo_safe_float':lambda x:float(x or 0),'_rzo_worker_device_fallback':lambda w:'worker-derived','time':time}
        exec(compile(ast.Module(body=nodes,type_ignores=[]),'fixture','exec'),g)
        out=g['_rzo_pool_connected_miners']()
        self.assertEqual((out['working'],out['watcher_identified'],out['fallback_identified'],out['hashrate_5m']),(2,2,0,110))
        self.assertEqual([(r['type'],r['best_share'],r['watcher']) for r in out['rows']],[('Avalon Q',30.0,1),('NerdQAxe++',20.0,1)])
        # A duplicate IP appearing after the last probe invalidates a cached device binding.
        rows.append(session(3,'10.80.10.201','other')); snapshot.update(payload(*rows))
        out=g['_rzo_pool_connected_miners']()
        self.assertEqual((out['working'],out['watcher_identified'],out['fallback_identified']),(3,1,2))
        # Incomplete response must never tag an unverifiable session as watcher.
        snapshot['session_count']=4
        with self.assertRaises(ValueError):g['_rzo_pool_connected_miners']()
        with self.assertRaises(ValueError):patch_server(src.replace('best = current_best','best = 123'))

if __name__=='__main__':unittest.main()
