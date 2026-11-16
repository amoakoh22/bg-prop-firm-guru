import unittest,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import london_orb as o
from datetime import datetime,timezone,date
def u(y,m,d,h,mi=0):return int(datetime(y,m,d,h,mi,tzinfo=timezone.utc).timestamp())
BASE=dict(now=u(2026,11,9,9,30),balance=5000,equity=5000,anchor=5000,high=5000,margin=0,new_margin=100,open_syms=[],symbol='EURUSD',side_by_sym={},new_today=0,today_pnl=0,total_pnl=0,kill=False)
class T(unittest.TestCase):
    def test_clock(self):
        self.assertEqual(o.server_offset(u(2026,11,8,12)),7200);self.assertEqual(o.server_offset(u(2026,7,1,12)),10800)
        self.assertEqual(o.server_to_utc(1794009599),1794009599-7200)
        self.assertEqual(o.london_local(u(2026,7,1,7)).hour,8);self.assertEqual(o.london_local(u(2026,11,9,8)).hour,8)
    def bars(self):
        b=[(u(2026,11,9,8,5*i),1.1,1.102,1.100,1.101) for i in range(12)]
        b+=[(u(2026,11,9,9,0),1.101,1.1025,1.1005,1.1015),(u(2026,11,9,9,5),1.1015,1.104,1.101,1.103)]
        return b
    def test_range_and_breakout(self):
        b=self.bars();r=o.opening_range(b,date(2026,11,9));self.assertEqual(r,(1.102,1.100))
        s=o.breakout(b,date(2026,11,9),r,0.001,0.0,1.5,2.0)
        self.assertEqual(s['side'],1);self.assertAlmostEqual(s['sl'],1.103-0.003);self.assertAlmostEqual(s['tp'],1.103+0.006);self.assertEqual(s['signal_close_utc'],u(2026,11,9,9,10))
        self.assertIsNone(o.breakout(b,date(2026,11,9),r,0.01,0.1,1.5,2.0))
        self.assertIsNone(o.opening_range(b[:11],date(2026,11,9)))
    def test_short_and_window(self):
        b=self.bars()[:12]+[(u(2026,11,9,12,0),1.1,1.1,1.09,1.09)]
        self.assertIsNone(o.breakout(b,date(2026,11,9),(1.102,1.1),0,0,1.5,2))
        b=self.bars()[:12]+[(u(2026,11,9,10,0),1.1,1.1,1.098,1.099)]
        self.assertEqual(o.breakout(b,date(2026,11,9),(1.102,1.1),0,0,1.5,2)['side'],-1)
    def test_sizing(self):
        self.assertEqual(o.lots_for(20,300,0.01,0.01,100),0.06)   # 20/(300+5)=0.0655
        self.assertEqual(o.lots_for(20,3000,0.01,0.01,100),0.0)    # min lot would exceed risk
        self.assertLessEqual(o.lots_for(20,95,0.01,0.01,100)*(95+5),20)
    def test_guards(self):
        self.assertEqual(o.entry_guard(**BASE),[])
        self.assertIn('KILL_SWITCH',o.entry_guard(**{**BASE,'kill':True}))
        self.assertIn('daily_stop_100',o.entry_guard(**{**BASE,'equity':4900}))
        self.assertNotIn('daily_stop_100',o.entry_guard(**{**BASE,'equity':4901}))
        self.assertIn('trailing_floor_buffer',o.entry_guard(**{**BASE,'equity':4800,'anchor':4800}))
        self.assertIn('margin_cap_50',o.entry_guard(**{**BASE,'new_margin':2500}))
        self.assertIn('max_open_3',o.entry_guard(**{**BASE,'open_syms':['US30','GBPUSD','NAS100']}))
        self.assertIn('one_per_symbol_no_hedge',o.entry_guard(**{**BASE,'open_syms':['EURUSD']}))
        self.assertIn('max_new_per_day_3',o.entry_guard(**{**BASE,'new_today':3}))
        self.assertIn('consistency_40pct',o.entry_guard(**{**BASE,'today_pnl':40,'total_pnl':100}))
        self.assertNotIn('consistency_40pct',o.entry_guard(**{**BASE,'today_pnl':39,'total_pnl':100}))
        self.assertIn('daily_anchor_unknown',o.entry_guard(**{**BASE,'anchor':None}))
        self.assertIn('reset_quiet_window',o.entry_guard(**{**BASE,'now':u(2026,11,9,22,1)}))
        self.assertIn('reset_quiet_window',o.entry_guard(**{**BASE,'now':u(2026,11,9,21,59)}))
    def test_paper_exit_minhold(self):
        p={'side':1,'entry_utc':1000,'sl':1.0,'tp':1.2,'deadline':10**9}
        self.assertIsNone(o.paper_exit(p,[(1050,1.21,1.2101)],1050))            # TP before 120s deferred
        self.assertEqual(o.paper_exit(p,[(1130,1.21,1.2101)],1130)[1],'TP')
        self.assertEqual(o.paper_exit(p,[(1010,0.99,0.9901)],1010)[1],'SL')    # SL never delayed
        q={'side':-1,'entry_utc':1000,'sl':1.2,'tp':1.0,'deadline':2000}
        self.assertEqual(o.paper_exit(q,[(1200,1.19,1.2)],1200)[1],'SL')        # short SL uses ask
        self.assertEqual(o.paper_exit(q,[(2000,1.1,1.1001)],2000)[1],'time_exit_20utc')
    def test_kill_blocks_entry_only(self):
        src=Path(o.__file__).read_text()
        self.assertNotIn("'action':1,'symbol':sym,'volume':p.volume" ,src.split('def entry_guard')[1].split('def paper_exit')[0])
        self.assertNotIn('KILL',src.split('def reconcile_live')[1].split('def close_paper')[0])  # exits unaffected by kill
    def test_order_send_only_in_live_paths(self):
        src=Path(o.__file__).read_text()
        self.assertEqual(src.count('order_send('),1);self.assertIn('order_check(',src)
        import mt5_readonly
        self.assertNotIn('order_send',mt5_readonly.ALLOWED)
        cfg=json.loads((Path(o.__file__).parent/'config.json').read_text());self.assertIsInstance(cfg['LIVE'],bool)
class FakeMT:
    def __init__(s,codes):s.codes=list(codes);s.sent=[]
    def symbol_info(s,x):return type('I',(),{'filling_mode':2})()
    def symbol_info_tick(s,x):return type('K',(),{'bid':1.1,'ask':1.1001})()
    def order_check(s,r):return type('C',(),{'retcode':0,'comment':'ok'})()
    def last_error(s):return (0,'')
    def order_send(s,r):
        s.sent.append(r);c=s.codes.pop(0)
        class R:
            def _asdict(self):return {'retcode':c,'order':1,'price':r['price']}
        return R()
class Live(unittest.TestCase):
    def eng(s,codes):
        import tempfile;d=Path(tempfile.mkdtemp());(d/'logs').mkdir();return o.Engine(d,None,FakeMT(codes))
    def test_requote_retry_once(s):
        e=s.eng([10004,10009]);r=e.send_live('EURUSD',0,0.1,1.1001,1.09,1.12);s.assertEqual(r['retcode'],10009);s.assertEqual(len(e.mt.sent),2)
        s.assertEqual(e.mt.sent[0]['type_filling'],1);s.assertEqual(e.mt.sent[0]['sl'],1.09);s.assertEqual(e.mt.sent[0]['magic'],o.MAGIC)
    def test_requote_twice_skips(s):
        e=s.eng([10004,10004]);r=e.send_live('EURUSD',0,0.1,1.1001,1.09,1.12);s.assertEqual(r['retcode'],10004);s.assertEqual(len(e.mt.sent),2)
    def test_hard_reject_no_retry(s):
        e=s.eng([10019]);r=e.send_live('EURUSD',0,0.1,1.1001,1.09,1.12);s.assertEqual(len(e.mt.sent),1)
    def test_no_mt_no_send(s):
        import tempfile;d=Path(tempfile.mkdtemp());(d/'logs').mkdir();s.assertIsNone(o.Engine(d,None,None).send_live('EURUSD',0,0.1,1,0.9,1.2))
    def test_adopt(s):
        e=s.eng([]);P=type('P',(),{'magic':o.MAGIC,'symbol':'US30','time':1794100000,'type':0,'price_open':100.,'sl':90.,'tp':120.,'volume':0.1,'ticket':5})
        A=type('A',(),{'positions_get':lambda self,**k:[P()],'order_calc_profit':lambda self,*a:-10.0})();e.adopt_live(A,1794100100);s.assertIn('main_b0_s1.5|US30',e.st['positions']);s.assertAlmostEqual(e.st['positions']['main_b0_s1.5|US30']['risk'],10.5)
if __name__=='__main__':unittest.main()
