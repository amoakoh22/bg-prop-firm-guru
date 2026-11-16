"""Read-only report of London ORB paper/shadow/live results."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from london_orb import stats
p=Path(__file__).resolve().parent/'logs'/'paper_trades.jsonl'
rows=[json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
names=sorted({r['variant'] for r in rows if 'variant' in r})
print(f"{len(rows)} log rows; entries={sum(r.get('event')=='entry' for r in rows)} rejected={sum(r.get('event')=='entry_rejected' for r in rows)}")
for n in names or ['(none yet)']:
    ex=[r for r in rows if r.get('event')=='exit' and r.get('variant')==n];print(n,json.dumps(stats(ex)))
for r in rows[-10:]:print(json.dumps(r)[:300])
