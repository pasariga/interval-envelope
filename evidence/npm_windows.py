"""Check a simulated partial cache of genuine public npm window totals; compare to public daily series and HiGHS.
Usage: python npm_windows.py --fetch; python npm_windows.py
Supply interval-envelope on PYTHONPATH if not installed. Dependencies for this validation only: scipy, numpy.
"""
from pathlib import Path
import json, sys, hashlib
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import numpy as np
from scipy import __version__ as scipy_version
from scipy.optimize import linprog
from interval_envelope import Envelope
HERE=Path(__file__).resolve().parent
anchor=date(2025,7,1)
def day(i): return (anchor+timedelta(days=i)).isoformat()
def url(kind,i,j):
    return f"https://api.npmjs.org/downloads/{kind}/{day(i)}:{day(j-1)}/typescript"
spans=[(i,i+7) for i in range(0,25,3)]
urls=[url("point",i,j) for i,j in spans]+[url("range",0,31)]
def fetch(u):
    with urlopen(u,timeout=25) as r:
        if r.status!=200: raise ValueError(r.status)
        return json.load(r)
if "--fetch" in sys.argv:
    with ThreadPoolExecutor(max_workers=3) as pool:
        docs=dict(zip(urls,pool.map(fetch,urls)))
    (HERE/"npm-cache.json").write_text(json.dumps(docs,indent=2,sort_keys=True)+"\n")
docs=json.loads((HERE/"npm-cache.json").read_bytes())
facts=[]
for i,j in spans:
    d=docs[url("point",i,j)]
    assert (d["package"],d["start"],d["end"])==("typescript",day(i),day(j-1))
    facts.append((i,j,d["downloads"],d["downloads"]))
env=Envelope([None]*31,facts)
# Range is a holdout, never used to construct solver inputs.
daily=docs[urls[-1]]
assert (daily["package"],daily["start"],daily["end"])==("typescript",day(0),day(30))
assert [e["day"] for e in daily["downloads"]]==[day(i) for i in range(31)]
truth=[e["downloads"] for e in daily["downloads"]]
assert all(sum(truth[i:j])==v for i,j,v,_ in facts)
A=np.asarray([[int(s<=k<t) for k in range(31)] for s,t,_,_ in facts])
B=np.array([v for _,_,v,_ in facts])
n=positive=unique=attained=0
out={}
for i in range(31):
    for j in range(i+1,32):
        lo,hi=env.bounds(i,j)
        c=np.array([int(i<=k<j) for k in range(31)])
        l=linprog(c,A_eq=A,b_eq=B,bounds=(0,None),method="highs")
        h=linprog(-c,A_eq=A,b_eq=B,bounds=(0,None),method="highs")
        assert l.success and h.success and abs(lo-l.fun)<1e-6 and abs(hi+h.fun)<1e-6
        actual=sum(truth[i:j]); assert lo<=actual<=hi
        for side,value in [("lower",lo),("upper",hi)]:
            w=env.witness(i,j,side)
            assert len(w)==31 and all(type(v) is int and v>=0 for v in w)
            assert all(sum(w[s:t])==v for s,t,v,_ in facts)
            assert sum(w[i:j])==value
            attained+=1
        n+=1; positive+=(lo>0); unique+=(lo==hi)
        if (i,j) in ((0,31),(0,14),(7,14),(14,21),(1,4),(9,11)):
            out[f"{day(i)}:{day(j-1)}"]={"lo":lo,"hi":hi,"observed_holdout":actual}
report={"scipy":scipy_version,"package":"typescript","year_month":"2025-07",
        "method":"9 independent npm point totals sampled every 3 days (7-day windows); complete daily range query held out; all nonempty contiguous queries checked",
        "windows":len(facts),"queried_intervals":n,"LP_optimizations":2*n,
        "source_consistent_integer_attainment_witnesses":attained,"positive_lower":positive,"unique_totals":unique,"examples":out,"fixture_sha256":hashlib.sha256((HERE/"npm-cache.json").read_bytes()).hexdigest()}
print(json.dumps(report,indent=2))
