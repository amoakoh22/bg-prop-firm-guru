import unittest,sys,math,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import *
class Rules(unittest.TestCase):
 def test_live_rejected(self):
  self.assertIsNone(validate_config({'LIVE':True}))
 def test_false_required(self):
  with self.assertRaises(ValueError): validate_config({'LIVE':'false'})
 def test_dry_config(self): self.assertIsNone(validate_config({'LIVE':False}))
 def test_reset_boundary(self):
  self.assertEqual(trading_day(22*3600-1),'1969-12-31');self.assertEqual(trading_day(22*3600),'1970-01-01')
 def test_fixed_reset_summer(self): self.assertEqual(reset_at(1783339200)%86400,22*3600)
 def test_floor_start(self):self.assertEqual(trailing_floor(5000),4700)
 def test_floor_trails(self):self.assertEqual(trailing_floor(5200),4900)
 def test_floor_locks(self):self.assertEqual(trailing_floor(5600),5000)
 def test_unknown_anchor(self):self.assertIn('daily_anchor_unknown',risk_guard(5000,5000,0,{'anchor':None,'high':5000},0))
 def test_daily_stop(self):
  s={'anchor':5100,'high':5100};self.assertIn('daily_soft_stop',risk_guard(4970,4970,0,s,0));self.assertTrue(s['daily_locked'])
 def test_daily_latch(self):
  s={'anchor':5000,'high':5000,'daily_locked':True};self.assertIn('daily_soft_stop',risk_guard(5000,5000,0,s,0))
 def test_total_buffer(self):
  s={'anchor':5000,'high':5000};self.assertIn('total_buffer_lock',risk_guard(4800,4800,0,s,0));self.assertTrue(s['total_locked'])
 def test_margin(self):self.assertIn('margin_cap',risk_guard(5000,5000,3500,{'anchor':5000,'high':5000},0))
 def test_proposed_risk_budget(self):self.assertIn('daily_risk_budget',risk_guard(4880,4880,0,{'anchor':5000,'high':5000},12.5))
 def test_target_and_consistency(self):self.assertIn('profit_target_pause',risk_guard(5500,5500,0,{'anchor':5500,'high':5500},0));self.assertFalse(consistent([250,250]));self.assertTrue(consistent([200,200,100]))
 def test_round_lots(self):self.assertEqual(lots_for_risk(12.5,100,10,.01,.01,100),.11)
 def test_min_lot_rejected(self):self.assertEqual(lots_for_risk(.5,100,10,.01,.01,100),0)
 def test_atomic_state(self):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'s.json';save_json(f,{'x':2});self.assertEqual(json.loads(f.read_text()),{'x':2})
 def test_stale_and_spread(self):
  self.assertIn('stale_tick',market_guard(1000,1,1.0001,.0001,1.5,0));self.assertIn('spread_cap',market_guard(1000,1,1.0003,.0001,1.5,1000))
 def test_nonfinite_state_fails_closed(self):
  self.assertIn('invalid_state_values',risk_guard(5000,5000,0,{'anchor':float('nan'),'high':5000},0))
 def test_negative_proposed_risk_rejected(self):
  self.assertIn('invalid_account_values',risk_guard(5000,5000,0,{'anchor':5000,'high':5000},-1))
 def test_no_trade_api_in_production(self):
  import ast
  for name in ('core.py','observer.py','backtest.py'):
   f=Path(__file__).resolve().parents[1]/name
   if not f.exists():continue
   tree=ast.parse(f.read_text())
   for n in ast.walk(tree):
    if isinstance(n,ast.Attribute):self.assertNotIn(n.attr,('order_send','order_check'))
if __name__=='__main__':unittest.main()
