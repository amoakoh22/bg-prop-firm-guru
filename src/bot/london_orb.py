"""London opening-range breakout (search finalist: buffer 0 x H1ATR, stop 1.5 range widths, target 2R).
Paper/shadow variants always simulated. Live execution only when config LIVE is true AND terminal trade_allowed."""
import math,json,time
from datetime import datetime,timezone,timedelta,date
from pathlib import Path
from core import trailing_floor,save_json,trading_day

MAIN={'name':'main_b0_s1.5','buffer':0.0,'stop':1.5,'target_r':2.0}
SHADOWS=[{'name':'shadow_b0.1_s1.5','buffer':0.1,'stop':1.5,'target_r':2.0},
         {'name':'shadow_b0_s1.0','buffer':0.0,'stop':1.0,'target_r':2.0},
         {'name':'shadow_b0.1_s1.0','buffer':0.1,'stop':1.0,'target_r':2.0}]
SYMBOLS={'EURUSD':{'pip':0.0001,'spread_pips':3.0},'US30':{'pip':1.0,'spread_pips':None}}
RISK_USD=20.0;NAS_RISK_USD=80.0;PORTFOLIO_RISK=100.0;WORST_CASE_DAILY=150.0;COMMISSION_LOT=5.0;MAX_OPEN=3;MAX_NEW_DAY=3;DAILY_STOP=100.0;FLOOR_BUFFER=100.0
MARGIN_CAP=0.50;MIN_HOLD=120;RESET_QUIET=120;CONSISTENCY=0.40;MAGIC=619001;NAS_MAGIC=619002;MAGICS={619001:'main_b0_s1.5',619002:'nas_overnight'};NAS='NAS100';NAS_K=1.0;ENTRY_STALE=180

def _nth_sunday(y,m,n):
    d=date(y,m,1);d+=timedelta(days=(6-d.weekday())%7);return d+timedelta(weeks=n-1)
def _last_sunday(y,m):
    d=date(y,m+1,1)-timedelta(days=1) if m<12 else date(y,12,31);return d-timedelta(days=(d.weekday()+1)%7)
def us_dst(u):
    dt=datetime.fromtimestamp(u,timezone.utc);y=dt.year
    s=datetime.combine(_nth_sunday(y,3,2),datetime.min.time(),timezone.utc)+timedelta(hours=7)
    e=datetime.combine(_nth_sunday(y,11,1),datetime.min.time(),timezone.utc)+timedelta(hours=6)
    return s<=dt<e
def uk_dst(u):
    dt=datetime.fromtimestamp(u,timezone.utc);y=dt.year
    s=datetime.combine(_last_sunday(y,3),datetime.min.time(),timezone.utc)+timedelta(hours=1)
    e=datetime.combine(_last_sunday(y,10),datetime.min.time(),timezone.utc)+timedelta(hours=1)
    return s<=dt<e
def server_offset(u):return 3600*(3 if us_dst(u) else 2)   # NY+7 server clock (confirmed: Fri close 23:59:59 server = 21:59:59 UTC)
def server_to_utc(s):return s-server_offset(s-2*3600)
def utc_to_server(u):return u+server_offset(u)
def london_local(u):return datetime.fromtimestamp(u+(3600 if uk_dst(u) else 0),timezone.utc)

def opening_range(bars_utc,lday):
    """bars_utc: list of (utc_start,o,h,l,c). Range = bars starting 08:00-09:00 London on lday; need 12 bars."""
    rg=[b for b in bars_utc if london_local(b[0]).date()==lday and 8<=london_local(b[0]).hour<9]
    if len(rg)<12:return None
    hi=max(b[2] for b in rg);lo=min(b[3] for b in rg)
    return (hi,lo) if hi>lo else None

def breakout(bars_utc,lday,rng,atr,buffer,stop,target_r,after=None):
    """First M5 close beyond range in 09:00-12:00 London. Returns dict or None."""
    hi,lo=rng;w=hi-lo
    for b in bars_utc:
        L=london_local(b[0])
        if L.date()!=lday or not 9<=L.hour+L.minute/60<12:continue
        close_t=b[0]+300
        if after is not None and close_t<=after:continue
        p=b[4];v=1 if p>hi+buffer*atr else -1 if p<lo-buffer*atr else 0
        if v:
            d=w*stop;return {'side':v,'signal_price':p,'signal_close_utc':close_t,'sl':p-v*d,'tp':p+v*d*target_r,'dist':d,'range_hi':hi,'range_lo':lo}
    return None

def lots_for(risk,stop_one_lot,vmin,step,vmax,commission=COMMISSION_LOT):
    if stop_one_lot<=0 or step<=0:return 0.0
    raw=risk/(stop_one_lot+commission);lots=math.floor((min(raw,vmax)+1e-12)/step)*step
    return round(lots,8) if lots+1e-12>=vmin else 0.0

def deadline_utc(u):return (u//86400)*86400+20*3600
def near_reset(u):
    r=(u-22*3600)%86400;return r<RESET_QUIET or r>86400-RESET_QUIET

def entry_guard(*,now,balance,equity,anchor,high,margin,new_margin,open_syms,symbol,side_by_sym,new_today,today_pnl,total_pnl,kill,open_risk=0.0,new_risk=0.0):
    r=[]
    if kill:r.append('KILL_SWITCH')
    if near_reset(now):r.append('reset_quiet_window')
    if anchor is None:r.append('daily_anchor_unknown')
    elif equity<=anchor-DAILY_STOP:r.append('daily_stop_100')
    if equity<=trailing_floor(high)+FLOOR_BUFFER:r.append('trailing_floor_buffer')
    if equity<=0 or (margin+new_margin)/equity>=MARGIN_CAP:r.append('margin_cap_50')
    if len(open_syms)>=MAX_OPEN:r.append('max_open_3')
    if symbol in open_syms or symbol in side_by_sym:r.append('one_per_symbol_no_hedge')
    if new_today>=MAX_NEW_DAY:r.append('max_new_per_day_3')
    if total_pnl>0 and today_pnl>=CONSISTENCY*total_pnl:r.append('consistency_40pct')
    if open_risk+new_risk>PORTFOLIO_RISK+1e-9:r.append('portfolio_risk_100')
    if anchor is not None and equity-open_risk-new_risk<anchor-WORST_CASE_DAILY:r.append('worst_case_below_anchor_minus_150')
    if balance>=5500:r.append('profit_target_reached')
    return r

def paper_exit(pos,ticks,now):
    """ticks: list of (utc_t,bid,ask). Returns (price,reason,t) or None. Min-hold: TP before 120s deferred; SL never delayed (flagged)."""
    v=pos['side']
    for t,bid,ask in ticks:
        if t<pos['entry_utc']:continue
        px=bid if v>0 else ask
        if (v>0 and px<=pos['sl']) or (v<0 and px>=pos['sl']):return px,'SL',t
        if (v>0 and px>=pos['tp']) or (v<0 and px<=pos['tp']):
            if t-pos['entry_utc']>=MIN_HOLD:return px,'TP',t
        if t>=pos['deadline'] and t-pos['entry_utc']>=MIN_HOLD:return px,'time_exit_20utc',t
    return None

def ny_local(u):return datetime.fromtimestamp(u-(4 if us_dst(u) else 5)*3600,timezone.utc)
def ny_to_utc(d,h,m):
    """NY wall clock d (date) h:m -> utc epoch"""
    naive=int(datetime(d.year,d.month,d.day,h,m,tzinfo=timezone.utc).timestamp())
    u=naive+5*3600
    return naive+4*3600 if us_dst(naive+4*3600) else u
def nas_exit_utc(entry_u):
    return ny_to_utc(ny_local(entry_u).date()+timedelta(days=1),9,30)
def nas_sessions(h1_utc):
    """Exact bg2/strats.dbars(tz=NY,hour_close=16): label=(NY time-16h).date, weekdays only; atr=TR rolling14 shifted 1; sma200 of closes."""
    lab={}
    for t,o,h,l,c in h1_utc:
        d=(ny_local(t)-timedelta(hours=16)).date()
        if d.weekday()>=5:continue
        x=lab.get(d)
        lab[d]=[x[0],max(x[1],h),min(x[2],l),c] if x else [o,h,l,c]
    days=sorted(lab);out={};trs=[];closes=[]
    for i,d in enumerate(days):
        o,h,l,c=lab[d];pc=lab[days[i-1]][3] if i else None
        tr=(h-l) if pc is None else max(h-l,abs(h-pc),abs(l-pc))
        atr=sum(trs[-14:])/14 if len(trs)>=14 else None
        closes.append(c);sma=sum(closes[-200:])/200 if len(closes)>=200 else None
        out[d]={'c':c,'atr':atr,'sma200':sma};trs.append(tr)
    return out
def nas_signal(sessions,now,k=NAS_K):
    """Entry window 18:15-19:15 NY on day ed; label a=ed-1 (not Friday, must exist), ed and exit day weekdays."""
    L=ny_local(now);ed=L.date()
    if not (L.hour*60+L.minute>=18*60+15 and L.hour*60+L.minute<19*60+15):return None,'outside_entry_window'
    a=ed-timedelta(days=1);xd=ed+timedelta(days=1)
    if ed.weekday()>4 or xd.weekday()>4:return None,'no_friday_weekend'
    r=sessions.get(a)
    if r is None or a.weekday()==4:return None,'no_session_label'
    if r['atr'] is None or r['sma200'] is None:return None,'insufficient_history'
    if not r['c']>r['sma200']:return None,'below_sma200'
    return {'label':a.isoformat(),'entry_day':ed.isoformat(),'close16':r['c'],'sma200':r['sma200'],'atr14':r['atr'],'stop_dist':k*r['atr'],'exit_utc':ny_to_utc(xd,9,30)},'signal'

class Engine:
    def __init__(self,root,log,mt=None):
        self.root=Path(root);self.log=log;self.mt=mt
        self.sp=self.root/'orb_state.json'
        try:self.st=json.loads(self.sp.read_text())
        except Exception:self.st={}
        for k,v in (('positions',{}),('days',{}),('paper',{}),('last_tick',{})):self.st.setdefault(k,v)
    def jl(self,name,row):
        with open(self.root/'logs'/name,'a',encoding='utf8') as f:f.write(json.dumps(row,allow_nan=False)+'\n')
    def bars(self,api,sym):
        r=api.copy_rates_from_pos(sym,5,0,400)  # TIMEFRAME_M5==5
        if r is None or len(r)==0:return []
        return [(server_to_utc(int(b['time'])),float(b['open']),float(b['high']),float(b['low']),float(b['close'])) for b in r]
    def atr(self,api,sym):
        r=api.copy_rates_from_pos(sym,16385,1,15)  # H1
        if r is None or len(r)<15:return None
        tr=[max(r[i]['high'],r[i-1]['close'])-min(r[i]['low'],r[i-1]['close']) for i in range(1,len(r))]
        return sum(tr)/len(tr)
    def ticks(self,api,sym,frm,to):
        t=api.copy_ticks_range(sym,datetime.fromtimestamp(utc_to_server(frm),timezone.utc),datetime.fromtimestamp(utc_to_server(to)+1,timezone.utc),1)  # COPY_TICKS_INFO
        if t is None:return []
        return [(server_to_utc(int(x['time_msc'])/1000),float(x['bid']),float(x['ask'])) for x in t if x['bid']>0 and x['ask']>0]
    def acct(self,name):
        return self.st['paper'].setdefault(name,{'balance':5000.0,'high':5000.0,'anchor':5000.0,'anchor_day':None,'days':{},'peak_eq':5000.0,'max_dd':0.0,'min_daily_rel':0.0})
    def step(self,api,cfg,s,a,term,now,hist):
        kill=(self.root/'KILL').exists();live_cfg=cfg.get('LIVE') is True;tday=s.get('day');lday=london_local(now).date()
        status={'strategy':'london_orb_live' if live_cfg else 'london_orb_paper','live_flag':live_cfg,'trade_allowed':bool(term.trade_allowed),'kill':kill,'symbols':{}}
        data={}
        if live_cfg:self.adopt_live(api,now)
        for sym in SYMBOLS:
            tk=api.symbol_info_tick(sym);info=api.symbol_info(sym);b=self.bars(api,sym);atr=self.atr(api,sym)
            data[sym]=(tk,info,b,atr)
            status['symbols'][sym]={'bid':getattr(tk,'bid',None),'ask':getattr(tk,'ask',None),'tick_utc':server_to_utc(tk.time) if tk else None,
              'tick_age_s':round(now-server_to_utc(tk.time),1) if tk else None,'m5_bars':len(b),'last_bar_utc':b[-1][0] if b else None,'h1_atr':atr,
              'range':opening_range(b,lday) if b else None}
        for var in [MAIN]+SHADOWS:
            name=var['name'];ac=self.acct(name)
            if ac['anchor_day']!=tday:ac['anchor_day']=tday;ac['anchor']=ac['balance']
            for sym,(tk,info,b,atr) in data.items():
                key=name+'|'+sym;pos=self.st['positions'].get(key)
                if pos and pos.get('mode')=='paper':
                    frm=max(self.st['last_tick'].get(key,pos['entry_utc']),pos['entry_utc']);tks=self.ticks(api,sym,frm,now)
                    if tks:self.st['last_tick'][key]=tks[-1][0]
                    ex=paper_exit(pos,tks,now)
                    if ex:self.close_paper(api,name,ac,sym,key,pos,*ex)
                    continue
                if pos and pos.get('mode')=='live':self.reconcile_live(api,name,ac,sym,key,pos,now);continue
                if not b or tk is None or atr is None or info is None:continue
                dk=name+'|'+sym+'|'+lday.isoformat()
                if dk in self.st['days']:continue
                rng=opening_range(b,lday)
                if not rng:continue
                closed=[x for x in b if x[0]+300<=now]
                sig=breakout(closed,lday,rng,atr,var['buffer'],var['stop'],var['target_r'])
                if not sig:continue
                self.st['days'][dk]='signal'
                if now-sig['signal_close_utc']>ENTRY_STALE:self.jl('paper_trades.jsonl',{'event':'signal_missed_stale','variant':name,'symbol':sym,**sig});continue
                live_syms=set(cfg.get('LIVE_SYMBOLS',list(SYMBOLS)))
                self.enter(api,cfg,a,term,name,ac,var,sym,tk,info,sig,now,kill,hist,s,live=(name==MAIN['name'] and live_cfg and sym in live_syms))
            eq=ac['balance'];ac['peak_eq']=max(ac['peak_eq'],eq);ac['max_dd']=max(ac['max_dd'],ac['peak_eq']-eq);ac['min_daily_rel']=min(ac['min_daily_rel'],eq-ac['anchor'])
        live_nas=live_cfg and bool(cfg.get('LIVE_NAS',True))
        try:status['nas_overnight']=self.nas_step(api,cfg,s,a,term,now,hist,kill,live_nas)
        except Exception as e:status['nas_overnight']={'error':type(e).__name__+': '+str(e)[:200]}
        save_json(self.sp,self.st);self.summary(now);return status
    def enter(self,api,cfg,a,term,name,ac,var,sym,tk,info,sig,now,kill,hist,s,live):
        v=sig['side'];entry=tk.ask if v>0 else tk.bid;spread=tk.ask-tk.bid;spec=SYMBOLS[sym]
        row={'variant':name,'symbol':sym,'side':'buy' if v>0 else 'sell','entry_price':entry,'sl':sig['sl'],'tp':sig['tp'],'spread':spread,'signal':sig,'utc':now}
        rej=[]
        if spec['spread_pips'] and spread/spec['pip']>spec['spread_pips']:rej.append('spread_limit')
        if v*(entry-sig['sl'])<=0 or v*(sig['tp']-entry)<=0:rej.append('geometry')
        stops=info.trade_stops_level*info.point
        if abs(entry-sig['sl'])<stops or abs(sig['tp']-entry)<stops:rej.append('stops_level')
        ot=0 if v>0 else 1;lots=0.0;risk=0.0;nm=0.0
        streak_cap=int(cfg.get('STREAK_HALF_RISK',0) or 0)
        eff_risk=RISK_USD*0.5 if (live and streak_cap>0 and self.st.get('live_loss_streak',0)>=streak_cap) else RISK_USD
        if not rej:
            one=api.order_calc_profit(ot,sym,1.0,entry,sig['sl'])
            if one is None:rej.append('calc_profit_failed')
            else:
                lots=lots_for(eff_risk,abs(one),info.volume_min,info.volume_step,info.volume_max);risk=lots*(abs(one)+COMMISSION_LOT)
                if lots<=0:rej.append('min_lot_exceeds_risk')
                else:
                    m=api.order_calc_margin(ot,sym,lots,entry);nm=m if m is not None else float('inf')
        open_syms=[k.split('|')[1] for k,p in self.st['positions'].items() if k.startswith(name+'|')]
        new_today=sum(1 for k,x in self.st['days'].items() if k.startswith(name+'|') and k.endswith(london_local(now).date().isoformat()) and x=='entered')
        if live:open_syms,new_today=self.live_counts(now)
        if live:
            days=list(hist['days'].values()) if hist else [];bal,eq,anc,high,mar=a.balance,a.equity,s.get('anchor'),s.get('high',5000),a.margin
            today=(hist['days'].get(s.get('day'),0) if hist else 0);tot=sum(days)
            if not term.trade_allowed:rej.append('autotrading_off')
            if not getattr(a,'trade_expert',False):rej.append('account_trade_expert_off')
            if [p for p in (api.positions_get(symbol=sym) or [])]:rej.append('broker_position_exists_on_symbol')
            pl_dd=float(cfg.get('PROFIT_LOCK_DD_USD',0) or 0)
            if pl_dd>0 and high>5000.0+pl_dd and (high-eq)>=pl_dd:rej.append('profit_lock_drawdown_halt')
        else:
            bal=eq=ac['balance'];anc=ac['anchor'];high=ac['high'];mar=sum(p.get('margin',0) for k,p in self.st['positions'].items() if k.startswith(name+'|'))
            today=ac['days'].get(s.get('day'),0);tot=ac['balance']-5000
        rej+=entry_guard(now=now,balance=bal,equity=eq,anchor=anc,high=high,margin=mar,new_margin=nm,open_syms=open_syms,symbol=sym,side_by_sym={},new_today=new_today,today_pnl=today,total_pnl=tot,kill=kill,open_risk=self.open_risk(True) if live else sum(p.get('risk',0) for k,p in self.st['positions'].items() if k.startswith(name+'|')),new_risk=risk)
        row.update(lots=lots,risk_usd=round(risk,2),new_margin=nm if math.isfinite(nm) else None)
        if rej:row.update(event='entry_rejected',reasons=rej,mode='live' if live else 'paper');self.jl('paper_trades.jsonl',row);return
        key=name+'|'+sym;pos={'side':v,'entry_utc':now,'entry':entry,'sl':sig['sl'],'tp':sig['tp'],'lots':lots,'risk':risk,'spread':spread,'deadline':deadline_utc(now),'margin':nm,'day':s.get('day')}
        if live:
            res=self.send_live(sym,ot,lots,entry,sig['sl'],sig['tp'])
            row.update(event='live_order',result=res)
            self.jl('live_trades.jsonl',row)
            if not res or res.get('retcode') not in (10009,10008):self.jl('paper_trades.jsonl',{**row,'event':'entry_rejected','reasons':['live_order_failed']});return
            pos.update(mode='live',ticket=res.get('order'),entry=res.get('price') or entry)
        else:pos['mode']='paper'
        self.st['positions'][key]=pos;self.st['days'][name+'|'+sym+'|'+london_local(now).date().isoformat()]='entered';self.st['last_tick'][key]=now
        if live:self.st.setdefault('live_entries',[]).append(now)
        row.update(event='entry',mode=pos['mode'],entry_price=pos['entry']);self.jl('paper_trades.jsonl',row)
    def filling(self,sym):
        fm=getattr(self.mt.symbol_info(sym),'filling_mode',0) or 0
        return 0 if fm&1 else 1 if fm&2 else 2   # FOK, IOC, RETURN
    def send_live(self,sym,ot,lots,price,sl,tp,position=None,comment='london_orb',magic=MAGIC):
        if self.mt is None:return None
        last=None
        for attempt in (1,2):
            tk=self.mt.symbol_info_tick(sym)
            if tk is None:return {'retcode':-1,'comment':'no_tick'}
            px=tk.ask if ot==0 else tk.bid
            if position is None and attempt==2:   # keep same SL/TP distance relative to fresh price check
                hi=tp if tp else float('inf');lo=tp if tp else 0.0
                if (ot==0 and not sl<px<hi) or (ot==1 and not lo<px<sl):return {'retcode':-2,'comment':'price_beyond_sl_tp'}
            req={'action':1,'symbol':sym,'volume':lots,'type':ot,'price':px,'deviation':20,'magic':magic,'comment':comment,'type_time':0,'type_filling':self.filling(sym)}
            if position is None:req.update(sl=sl,tp=tp or 0.0)
            else:req['position']=position
            chk=self.mt.order_check(req)
            if chk is None or chk.retcode not in (0,10009):
                last={'retcode':getattr(chk,'retcode',None),'comment':'order_check:'+str(getattr(chk,'comment',self.mt.last_error())),'attempt':attempt}
                self.jl('live_trades.jsonl',{'event':'order_check_fail',**last});continue
            r=self.mt.order_send(req)
            last=r._asdict() if r is not None else {'retcode':None,'comment':str(self.mt.last_error())}
            last['attempt']=attempt;self.jl('live_trades.jsonl',{'event':'order_result','symbol':sym,**{k:v for k,v in last.items() if k!='request'}})
            if last.get('retcode') in (10009,10008):return last
            if last.get('retcode') not in (10004,10020,10021,10006,None):break  # retry only requote/price changed/off quotes/rejected
        return last
    def adopt_live(self,api,now):
        """Startup/each-cycle reconcile: broker positions with our magic always mirrored in state; prevents duplicate entries."""
        for p in (api.positions_get() or []):
            if getattr(p,'magic',0) not in MAGICS:continue
            key=MAGICS[p.magic]+'|'+p.symbol
            if key not in self.st['positions']:
                t=server_to_utc(p.time);v=1 if p.type==0 else -1
                self.st['positions'][key]={'side':v,'entry_utc':t,'entry':p.price_open,'sl':p.sl,'tp':p.tp,'lots':p.volume,'risk':(abs(api.order_calc_profit(p.type,p.symbol,p.volume,p.price_open,p.sl) or 0)+COMMISSION_LOT*p.volume) if p.sl else PORTFOLIO_RISK,'spread':None,'deadline':deadline_utc(t) if p.magic==MAGIC else nas_exit_utc(t),'margin':0,'day':trading_day(t),'mode':'live','ticket':p.ticket,'magic':p.magic}
                self.st['days'][key+'|'+london_local(t).date().isoformat()]='entered'
                self.jl('live_trades.jsonl',{'event':'adopted_existing_position','symbol':p.symbol,'ticket':p.ticket,'utc':now})
    def reconcile_live(self,api,name,ac,sym,key,pos,now):
        mg=pos.get('magic',MAGIC);ps=[p for p in (api.positions_get(symbol=sym) or []) if p.magic==mg]
        if ps:
            p=ps[0]
            if now>=pos['deadline'] and now-pos['entry_utc']>=MIN_HOLD and self.mt is not None:
                r=self.send_live(sym,1 if p.type==0 else 0,p.volume,None,None,None,position=p.ticket,comment='time_exit',magic=mg);self.jl('live_trades.jsonl',{'event':'time_exit','symbol':sym,'utc':now,'result':{k:v for k,v in (r or {}).items() if k!='request'}})
            return
        deals=api.history_deals_get(datetime.fromtimestamp(utc_to_server(pos['entry_utc'])-60,timezone.utc),datetime.fromtimestamp(utc_to_server(now)+60,timezone.utc)) or []
        out=[d for d in deals if d.magic==mg and d.symbol==sym and d.entry in (1,2,3)]
        pnl=sum(d.profit+d.commission+d.swap+getattr(d,'fee',0) for d in deals if d.magic==mg and d.symbol==sym)
        px=out[-1].price if out else None;t=server_to_utc(out[-1].time) if out else now
        self.finish(name,ac,sym,key,pos,px,'broker_close',t,pnl)
    def close_paper(self,api,name,ac,sym,key,pos,px,reason,t):
        one=api.order_calc_profit(0 if pos['side']>0 else 1,sym,1.0,pos['entry'],px) or 0.0
        self.finish(name,ac,sym,key,pos,px,reason,t,one*pos['lots']-COMMISSION_LOT*pos['lots'])
    def finish(self,name,ac,sym,key,pos,px,reason,t,pnl):
        ac['balance']+=pnl if pos['mode']=='paper' else 0;ac['high']=max(ac['high'],ac['balance'])
        d=pos.get('day') or trading_day(t);ac['days'][d]=ac['days'].get(d,0)+pnl
        row={'event':'exit','mode':pos['mode'],'variant':name,'symbol':sym,'side':'buy' if pos['side']>0 else 'sell','entry_utc':datetime.fromtimestamp(pos['entry_utc'],timezone.utc).isoformat(),'exit_utc':datetime.fromtimestamp(t,timezone.utc).isoformat(),
             'entry_price':pos['entry'],'exit_price':px,'sl':pos['sl'],'tp':pos['tp'],'spread':pos['spread'],'lots':pos['lots'],'risk_usd':round(pos['risk'],2),'usd':round(pnl,2),'R':round(pnl/pos['risk'],3) if pos['risk'] else None,
             'reason':reason,'held_s':round(t-pos['entry_utc'],1),'under_120s':t-pos['entry_utc']<MIN_HOLD}
        self.jl('paper_trades.jsonl',row);self.st['positions'].pop(key,None);self.st['last_tick'].pop(key,None)
        if pos.get('mode')=='live':
            self.st['live_loss_streak']=0 if pnl>0 else int(self.st.get('live_loss_streak',0))+1
    def open_risk(self,live):
        return sum(p.get('risk',0) or 0 for k,p in self.st['positions'].items() if (p.get('mode')=='live')==live and (live or True))
    def live_counts(self,now):
        open_syms=[k.split('|')[1] for k,p in self.st['positions'].items() if p.get('mode')=='live']
        day=trading_day(now);n=sum(1 for t in self.st.get('live_entries',[]) if trading_day(t)==day)
        return open_syms,n
    def nas_step(self,api,cfg,s,a,term,now,hist,kill,live_cfg):
        name='nas_overnight';key=name+'|'+NAS;ac=self.acct(name)
        if ac['anchor_day']!=s.get('day'):ac['anchor_day']=s.get('day');ac['anchor']=ac['balance']
        pk=key if key in self.st['positions'] else key+'#shadow' if key+'#shadow' in self.st['positions'] else None
        pos=self.st['positions'].get(pk) if pk else None
        tk=api.symbol_info_tick(NAS);info=api.symbol_info(NAS)
        st={'symbol':NAS,'armed':bool(live_cfg and term.trade_allowed),'bid':getattr(tk,'bid',None),'tick_age_s':round(now-server_to_utc(tk.time),1) if tk else None,
            'swap_mode':getattr(info,'swap_mode',None),'swap_long':getattr(info,'swap_long',None),'next_entry_window_ny':'18:15-19:15 Tue-Thu (exact bg2 labels)'}
        if pos:
            st['open']=True
            if pos.get('mode')=='live':self.reconcile_live(api,name,ac,NAS,pk,pos,now)
            else:
                frm=max(self.st['last_tick'].get(pk,pos['entry_utc']),pos['entry_utc']);tks=self.ticks(api,NAS,frm,now)
                if tks:self.st['last_tick'][pk]=tks[-1][0]
                ex=paper_exit(pos,tks,now)
                if ex:self.close_paper(api,name+('_shadow_minlot' if pos.get('shadow_minlot') else ''),ac,NAS,pk,pos,*ex)
            return st
        r=api.copy_rates_from_pos(NAS,16385,0,6000)
        if r is None or len(r)<300:st['reason']='h1_history_unavailable';return st
        bars=[(server_to_utc(int(b['time'])),float(b['open']),float(b['high']),float(b['low']),float(b['close'])) for b in r if server_to_utc(int(b['time']))+3600<=now]
        sess=nas_sessions(bars);sig,why=nas_signal(sess,now);st['reason']=why
        last=sess[max(sess)] if sess else None;st['last_session']={'label':max(sess).isoformat(),**last} if sess else None
        if not sig:return st
        dk=key+'|'+sig['entry_day']
        if dk in self.st['days']:st['reason']='already_handled_today';return st
        self.st['days'][dk]='signal'
        if tk is None or info is None:self.jl('paper_trades.jsonl',{'event':'entry_rejected','variant':name,'symbol':NAS,'reasons':['no_quote'],'utc':now});return st
        entry=tk.ask;sl=entry-sig['stop_dist'];rej=[]
        if sig['stop_dist']<info.trade_stops_level*info.point:rej.append('stops_level')
        one=api.order_calc_profit(0,NAS,1.0,entry,sl);lots=lots_for(NAS_RISK_USD,abs(one),info.volume_min,info.volume_step,info.volume_max) if one is not None else 0.0
        risk=lots*(abs(one or 0)+COMMISSION_LOT);minrisk=info.volume_min*(abs(one or 0)+COMMISSION_LOT)
        if lots<=0:rej.append('min_lot_exceeds_risk')
        nm=api.order_calc_margin(0,NAS,max(lots,info.volume_min),entry) or float('inf')
        live=live_cfg
        if live:
            open_syms,new_today=self.live_counts(now);days=list(hist['days'].values()) if hist else []
            bal,eq,anc,high,mar=a.balance,a.equity,s.get('anchor'),s.get('high',5000),a.margin;today=(hist['days'].get(s.get('day'),0) if hist else 0);tot=sum(days)
            if not term.trade_allowed:rej.append('autotrading_off')
            if not getattr(a,'trade_expert',False):rej.append('account_trade_expert_off')
            if api.positions_get(symbol=NAS):rej.append('broker_position_exists_on_symbol')
        else:
            open_syms=[k.split('|')[1] for k in self.st['positions'] if k.startswith(name+'|')];new_today=0
            bal=eq=ac['balance'];anc=ac['anchor'];high=ac['high'];mar=0;today=ac['days'].get(s.get('day'),0);tot=ac['balance']-5000
        rej+=entry_guard(now=now,balance=bal,equity=eq,anchor=anc,high=high,margin=mar,new_margin=nm,open_syms=open_syms,symbol=NAS,side_by_sym={},new_today=new_today,today_pnl=today,total_pnl=tot,kill=kill,open_risk=self.open_risk(True) if live else 0.0,new_risk=risk)
        row={'variant':name,'symbol':NAS,'side':'buy','entry_price':entry,'sl':sl,'tp':None,'spread':tk.ask-tk.bid,'lots':lots,'risk_usd':round(risk,2),'min_lot_risk_usd':round(minrisk,2),'signal':sig,'utc':now,
             'swap_note':'entry 18:15 NY is after 17:00 NY rollover and exit 09:30 NY precedes next rollover: expected swap $0 (swap_mode %s, swap_long %s)'%(info.swap_mode,info.swap_long)}
        pos={'side':1,'entry_utc':now,'entry':entry,'sl':sl,'tp':10**12,'lots':lots,'risk':risk,'spread':tk.ask-tk.bid,'deadline':sig['exit_utc'],'margin':nm,'day':s.get('day'),'magic':NAS_MAGIC}
        if rej:
            row.update(event='entry_rejected',reasons=rej,mode='live' if live else 'paper');self.jl('paper_trades.jsonl',row)
            if rej==['min_lot_exceeds_risk'] or 'min_lot_exceeds_risk' in rej:   # research shadow at minimum lot
                self.st['positions'][key+'#shadow']=dict(pos,mode='paper',lots=info.volume_min,risk=minrisk,shadow_minlot=True)
            return st
        if live:
            res=self.send_live(NAS,0,lots,entry,sl,None,comment='nas_overnight',magic=NAS_MAGIC);row.update(event='live_order',result={k:v for k,v in (res or {}).items() if k!='request'});self.jl('live_trades.jsonl',row)
            if not res or res.get('retcode') not in (10009,10008):self.jl('paper_trades.jsonl',{**row,'event':'entry_rejected','reasons':['live_order_failed']});return st
            pos.update(mode='live',ticket=res.get('order'),entry=res.get('price') or entry);self.st.setdefault('live_entries',[]).append(now)
        else:pos['mode']='paper'
        self.st['positions'][key]=pos;self.st['days'][dk]='entered';row.update(event='entry',mode=pos['mode']);self.jl('paper_trades.jsonl',row);return st
    def summary(self,now):
        out={'updated_utc':datetime.fromtimestamp(now,timezone.utc).isoformat(),'nano_limits':{'daily_loss':200,'trailing':300,'bot_daily_stop':DAILY_STOP},'variants':{}}
        rows=[]
        p=self.root/'logs'/'paper_trades.jsonl'
        if p.exists():rows=[json.loads(l) for l in p.read_text().splitlines() if l.strip()]
        for name in [MAIN['name']]+[v['name'] for v in SHADOWS]+['nas_overnight','nas_overnight_shadow_minlot']:
            ex=[r for r in rows if r.get('event')=='exit' and r['variant']==name];out['variants'][name]=stats(ex)|{'paper_account':self.acct(name),'open':[k for k in self.st['positions'] if k.startswith(name+'|')]}
        save_json(self.root/'logs'/('paper_summary-'+datetime.fromtimestamp(now,timezone.utc).date().isoformat()+'.json'),out)

def stats(ex):
    w=[r['usd'] for r in ex if r['usd']>0];l=[-r['usd'] for r in ex if r['usd']<=0];cum=0;peak=0;dd=0
    for r in ex:cum+=r['usd'];peak=max(peak,cum);dd=max(dd,peak-cum)
    return {'trades':len(ex),'win_rate':len(w)/len(ex) if ex else None,'pf':(sum(w)/sum(l)) if l and sum(l)>0 else None,'cum_R':round(sum(r['R'] or 0 for r in ex),3),'cum_usd':round(sum(r['usd'] for r in ex),2),'max_dd_usd':round(dd,2),'dd_vs_trailing_300':round(dd/300,3),'under_120s':sum(1 for r in ex if r['under_120s'])}
