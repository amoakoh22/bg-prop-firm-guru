import unittest,sys,tempfile,json
from pathlib import Path
from types import SimpleNamespace as N
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import observer
from mt5_readonly import ReadOnly
class Fake:
 def __getattr__(self,name):raise AssertionError('Unexpected API call '+name)
 def account_info(self):return N(login=observer.EXPECTED_LOGIN,server='BlueGuardian-Server',currency='USD',balance=5000,equity=5000,margin=0)
 def terminal_info(self):return N(connected=True,trade_allowed=False)
 def positions_get(self):return []
 def orders_get(self):return []
 def history_deals_get(self,*_):return [N(time_msc=1000,ticket=1,time=1,type=2,entry=0,profit=5000,commission=0,swap=0,fee=0)]
 def symbol_info(self,*_):return N()
 def symbol_info_tick(self,*_):return N(bid=1.1,ask=1.1001,time=1794164400-86400)
 def copy_rates_from_pos(self,*_):return [{'time':1794164400-(301-i)*3600,'open':1.1,'high':1.2,'low':1.,'close':1.1} for i in range(300)]
class Log:
 def __init__(self):self.items=[]
 def info(self,x):self.items.append(json.loads(x))
class ObserverTests(unittest.TestCase):
 def test_closed_market_cycle_has_no_execution(self):
  old=observer.ROOT
  with tempfile.TemporaryDirectory() as d:
   observer.ROOT=Path(d);(observer.ROOT/'logs').mkdir();s={};l=Log()
   out=observer.cycle(ReadOnly(Fake()),{'LIVE':False,'PHASE':'evaluation','ACCOUNT_CREATED_UTC':1794096000},s,l,1794164400)
   self.assertEqual(out["mode"],"PAPER");self.assertEqual(out["daily_anchor"],5000);self.assertIn('stale_tick',out['last_check_reasons']['EURUSD'])
   (observer.ROOT/'KILL').touch();out=observer.cycle(ReadOnly(Fake()),{'LIVE':False,'PHASE':'evaluation','ACCOUNT_CREATED_UTC':1794096000},s,l,1794164415)
   self.assertIn('KILL_SWITCH',out['last_check_reasons']['EURUSD']);self.assertIn('london_orb_engine_separate',out['last_check_reasons']['EURUSD'])
  observer.ROOT=old
 def test_forbidden_api_not_available(self):
  with self.assertRaises(AttributeError):getattr(ReadOnly(Fake()),'order_'+'send')
 def test_funding_history_unknown(self):self.assertIn('history_balance_unknown',observer.history_state([],5000)['errors'])
 def test_history_and_fees(self):
  ds=Fake().history_deals_get();ds.append(N(time_msc=2000,ticket=2,time=2,type=0,entry=1,profit=20,commission=-2,swap=-1,fee=0))
  out=observer.history_state(ds,5017);self.assertEqual(out['high'],5017);self.assertEqual(sum(out['days'].values()),17)
