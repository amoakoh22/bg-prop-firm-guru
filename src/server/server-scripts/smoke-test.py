import subprocess,time,json,os
from pathlib import Path
log=open('/opt/mt5/logs/smoke-launch.log','w')
p=subprocess.Popen(['/opt/mt5/start-mt5.sh'],stdout=log,stderr=log)
samples=[]
for i in range(14):
    time.sleep(5)
    raw=subprocess.run(['ps','-u','mt5','-o','pid=,etimes=,rss=,comm=,args='],capture_output=True,text=True).stdout
    rows=[r.split(None,3) for r in raw.splitlines()]
    terminal=[r for r in rows if 'terminal64.exe' in r[3]]
    samples.append({'seconds':5*(i+1),'total_rss_kib':sum(int(r[2]) for r in rows),'terminal':terminal})
    print(json.dumps(samples[-1]),flush=True)
    if p.poll() is not None:
        print('LAUNCHER_EXIT',p.returncode,flush=True)
        break
print('STOP',subprocess.run(['/opt/mt5/stop-mt5.sh'],capture_output=True,text=True).__dict__.get('stdout'),flush=True)
try: print('FINAL_EXIT',p.wait(timeout=30),flush=True)
except subprocess.TimeoutExpired: print('CLEAN_STOP_TIMEOUT',flush=True)
Path('/opt/mt5/logs/smoke-test.json').write_text(json.dumps(samples,indent=2))
print(subprocess.run(['free','-m'],capture_output=True,text=True).stdout,flush=True)
