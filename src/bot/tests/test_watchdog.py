import unittest,sys,json,os,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import autotrade_watchdog as w
class W(unittest.TestCase):
    def setUp(s):
        s.d=tempfile.mkdtemp();os.makedirs(s.d+'/logs');w.B=s.d;w.LOG=s.d+'/logs/wd.jsonl';w.FLAG=s.d+'/logs/flag'
        json.dump({'LIVE':True},open(s.d+'/config.json','w'));s.calls=[]
        w.subprocess.run=lambda a,**k:(s.calls.append(a),type('R',(),{'stdout':'123\n'})())[1]
        w.time.sleep=lambda x:None
        w.open_orig=open
    def summ(s,ta):json.dump({'orb':{'trade_allowed':ta}},open(s.d+'/logs/summary-2026-11-08.json','w'))
    def test_never_toggle_when_true(s):
        s.summ(True);w.main(False);s.assertEqual(s.calls,[])
    def test_live_false_noop(s):
        json.dump({'LIVE':False},open(s.d+'/config.json','w'));s.summ(False);w.main(False);s.assertEqual(s.calls,[])
    def test_stale_noop(s):
        s.summ(False);p=s.d+'/logs/summary-2026-11-08.json';os.utime(p,(time.time()-300,time.time()-300));w.main(False);s.assertEqual(s.calls,[])
    def test_toggle_once_per_incident(s):
        s.summ(False);open(s.d+'/logs/flag','w').write('x');w.main(False);s.assertEqual(s.calls,[])
