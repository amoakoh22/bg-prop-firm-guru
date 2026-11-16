import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from state import advance_day
class ResetTests(unittest.TestCase):
 def test_unknown_start(self):
  s={};advance_day(s,1000,5000,5000,0);self.assertIsNone(s['anchor'])
 def test_observed_flat_reset(self):
  s={};advance_day(s,22*3600-10,5000,5000,0);advance_day(s,22*3600+10,5000,5000,0);self.assertEqual(s['anchor'],5000)
 def test_missed_reset_unknown(self):
  s={};advance_day(s,22*3600-1000,5000,5000,0);advance_day(s,22*3600+10,5000,5000,0);self.assertIsNone(s['anchor'])
 def test_open_reset_unknown(self):
  s={};advance_day(s,22*3600-10,5000,5100,1);advance_day(s,22*3600+10,5000,5100,1);self.assertIsNone(s['anchor'])
 def test_exact_reset_higher_positive(self):
  s={};advance_day(s,22*3600,5000,5100,1);self.assertEqual(s['anchor'],5100)
 def test_exact_reset_higher_negative(self):
  s={};advance_day(s,22*3600,5000,4900,1);self.assertEqual(s['anchor'],5000)
 def test_day_releases_daily_only(self):
  s={'day':'1969-12-31','daily_locked':True,'total_locked':True};advance_day(s,22*3600,5000,5000,0);self.assertFalse(s['daily_locked']);self.assertTrue(s['total_locked'])
