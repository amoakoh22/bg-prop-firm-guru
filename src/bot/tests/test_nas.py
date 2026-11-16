import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import london_orb as o
from datetime import datetime,timezone,date,timedelta
def u(y,m,d,h,mi=0):return int(datetime(y,m,d,h,mi,tzinfo=timezone.utc).timestamp())
def h1(days,start=date(2026,1,1),up=True):
    out=[];d=start;i=0
    while len({x for x in out})<10**9 and i<days:
        if d.weekday()<5:
            for hh in range(24):
                t=o.ny_to_utc(d,0,0)+hh*3600;p=20000+(i*10 if up else -i*10)
                out.append((t,p,p+50,p-50,p))
            i+=1
        d+=timedelta(days=1)
    return out
class N(unittest.TestCase):
    def test_ny_clock(self):
        self.assertEqual(o.ny_to_utc(date(2026,11,10),18,15),u(2026,11,10,23,15))
        self.assertEqual(o.ny_to_utc(date(2026,7,1),18,15),u(2026,7,1,22,15))
        self.assertEqual(o.nas_exit_utc(u(2026,11,10,23,15)),u(2026,11,11,14,30))
        self.assertFalse(o.near_reset(o.ny_to_utc(date(2026,11,10),18,15)))
    def test_sessions_atr_shift_and_sma(self):
        s=o.nas_sessions(h1(260));ds=sorted(s)
        self.assertIsNone(s[ds[13]]['atr']);self.assertIsNotNone(s[ds[14]]['atr'])
        self.assertIsNone(s[ds[198]]['sma200']);self.assertIsNotNone(s[ds[-1]]['sma200'])
        self.assertTrue(all(d.weekday()<5 for d in ds))
    def test_signal_rules(self):
        s=o.nas_sessions(h1(300,up=True));last=max(s)
        # find an entry day ed = label+1 that is Tue-Thu
        a=max(d for d in s if d.weekday() in (0,1,2));ed=a+timedelta(days=1)
        sig,why=o.nas_signal(s,o.ny_to_utc(ed,18,20));self.assertEqual(why,'signal')
        self.assertAlmostEqual(sig['stop_dist'],s[a]['atr']);self.assertEqual(sig['exit_utc'],o.ny_to_utc(ed+timedelta(days=1),9,30))
        self.assertEqual(o.nas_signal(s,o.ny_to_utc(ed,18,10))[1],'outside_entry_window')
        self.assertEqual(o.nas_signal(s,o.ny_to_utc(ed,19,20))[1],'outside_entry_window')
        fri=next(d for d in [ed+timedelta(days=i) for i in range(7)] if d.weekday()==4)
        self.assertEqual(o.nas_signal(s,o.ny_to_utc(fri,18,20))[1],'no_friday_weekend')
        mon=next(d for d in [ed+timedelta(days=i) for i in range(7)] if d.weekday()==0)
        self.assertIsNone(o.nas_signal(s,o.ny_to_utc(mon,18,20))[0])   # exact bg2 logic: Sunday label dropped -> no Monday entry
        sd=o.nas_sessions(h1(300,up=False));a2=max(d for d in sd if d.weekday() in (0,1,2))
        self.assertEqual(o.nas_signal(sd,o.ny_to_utc(a2+timedelta(days=1),18,20))[1],'below_sma200')
    def test_shared_limits(self):
        import tempfile;d=Path(tempfile.mkdtemp());(d/'logs').mkdir();e=o.Engine(d,None,None)
        now=u(2026,11,10,23,15)
        e.st['positions']={'main_b0_s1.5|EURUSD':{'mode':'live'},'main_b0_s1.5|US30':{'mode':'live'},'shadow_b0_s1.0|EURUSD':{'mode':'paper'}}
        e.st['live_entries']=[now-600,now-1200,now-86400*2]
        syms,n=e.live_counts(now);self.assertEqual(sorted(syms),['EURUSD','US30']);self.assertEqual(n,2)
        b=dict(now=now,balance=5000,equity=5000,anchor=5000,high=5000,margin=0,new_margin=100,side_by_sym={},today_pnl=0,total_pnl=0,kill=False,symbol='NAS100')
        self.assertEqual(o.entry_guard(open_syms=syms,new_today=n,**b),[])
        self.assertIn('max_open_3',o.entry_guard(open_syms=syms+['X'],new_today=n,**b))
        self.assertIn('max_new_per_day_3',o.entry_guard(open_syms=syms,new_today=3,**b))
    def test_nas_sizing_minlot(self):
        # broker: 1 lot = $10/pt; ADR ~800 -> 1-lot loss $8007; min lot 0.01 = $80 > $20 -> no live trade
        self.assertEqual(o.lots_for(20,8007.6,0.01,0.01,50),0.0)
        self.assertEqual(o.lots_for(20,1500,0.01,0.01,50),0.01)
    def test_nas_80_cap(self):
        self.assertEqual(o.lots_for(o.NAS_RISK_USD,7382.5,0.01,0.01,50),0.01)
        self.assertEqual(o.lots_for(o.NAS_RISK_USD,3000,0.01,0.01,50),0.02)   # next step within $80 -> 0.02
        self.assertEqual(o.lots_for(o.NAS_RISK_USD,8000,0.01,0.01,50),0.0)    # 0.01 would be $80.05 -> skip
        self.assertEqual(o.RISK_USD,20.0)
    def test_portfolio_and_worst_case(self):
        b=dict(now=u(2026,11,10,23,15),balance=5000,equity=5000,anchor=5000,high=5000,margin=0,new_margin=100,side_by_sym={},new_today=0,today_pnl=0,total_pnl=0,kill=False,symbol='NAS100',open_syms=['EURUSD'])
        self.assertEqual(o.entry_guard(open_risk=20,new_risk=74,**b),[])
        self.assertIn('portfolio_risk_100',o.entry_guard(open_risk=40,new_risk=74,**b))
        self.assertIn('worst_case_below_anchor_minus_150',o.entry_guard(**{**b,'equity':4930},open_risk=20,new_risk=74))
        self.assertNotIn('worst_case_below_anchor_minus_150',o.entry_guard(**{**b,'equity':4960},open_risk=20,new_risk=74))
    def test_magics(self):
        self.assertEqual(set(o.MAGICS),{619001,619002})
