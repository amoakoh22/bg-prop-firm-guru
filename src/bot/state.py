from core import trading_day,reset_at

def advance_day(s,now,balance,equity,positions):
    previous=s.get('last');day=trading_day(now);reset=reset_at(now)
    if previous and now<previous['time']-1:s['corrupt']=True
    if s.get('day')!=day:
        s.update(day=day,anchor=None,daily_locked=False)
        # Exact sample, or flat unchanged account continuously observed across reset.
        if now==reset:s['anchor']=max(balance,equity)
        elif previous and previous['time']<reset<=now and now-previous['time']<=45:
            if positions==previous['positions']==0 and abs(previous['balance']-balance)<.001 and abs(balance-equity)<.001 and abs(previous['equity']-balance)<.001:s['anchor']=max(balance,equity)
    s['last']={'time':now,'balance':balance,'equity':equity,'positions':positions}
