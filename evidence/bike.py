"""Held-out public count example; no downloading or source redistribution."""
import argparse,csv,hashlib,io,json,zipfile,time,statistics as stats
from collections import defaultdict
from pathlib import Path
import numpy as np
import scipy
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path
from interval_envelope import Envelope
from audit import witness_ok
def data(path):
    with zipfile.ZipFile(path) as z:
        read=lambda name:list(csv.DictReader(io.StringIO(z.read(name).decode())))
        daily={r['dteday']:int(r['cnt']) for r in read('day.csv')}
        hours=defaultdict(dict)
        for r in read('hour.csv'):
            d,h,n=r['dteday'],int(r['hr']),int(r['cnt'])
            if h in hours[d]: raise ValueError('repeated hour')
            hours[d][h]=n
    ans=[]
    for d,row in sorted(hours.items()):
        if set(row)!=set(range(24)): continue
        x=[row[i] for i in range(24)]
        assert daily[d]==sum(x)
        ans.append((d,x,daily[d]))
    return ans,len(hours)

def facts(x,daily,extra):
    windows=[(i,i+6) for i in range(0,24,6)]
    if extra: windows+= [(i,i+6) for i in range(1,19,3)]
    return [(0,24,daily,daily)]+[(i,j,sum(x[i:j]),sum(x[i:j])) for i,j in windows]

def native(model):
    ed={}
    for e in model.edges: ed[e.a,e.b]=min(ed.get((e.a,e.b),e.limit),e.limit)
    row,col=zip(*ed)
    g=csr_matrix((list(ed.values()),(row,col)),shape=(model.n+1,model.n+1),dtype=float)
    return shortest_path(g,directed=True,method='FW')
def lp(f,a,b):
    A=np.array([[int(i<=k<j) for k in range(24)] for i,j,_,_ in f])
    z=np.array([l for _,_,l,_ in f]);c=np.array([float(a<=k<b) for k in range(24)])
    vs=[]
    for sign in (1,-1):
        r=linprog(sign*c,A_eq=A,b_eq=z,bounds=(0,None),method='highs')
        assert r.success
        vs.append(sign*r.fun)
    return tuple(vs)

def bench(path):
    checksum=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    if checksum != "b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401":
        raise ValueError("unexpected UCI archive; review provenance before rerunning")
    days,nraw=data(path)
    nq=solved=sd=nt=nd=naivebad=exact=0;wid=[];wid0=[];examples=[]
    tgraph=tnative=tlp=0.;nlp=0
    for di,(d,x,total) in enumerate(days):
        plain=facts(x,total,False); enriched=facts(x,total,True)
        m0=Envelope([None]*24,plain)
        tick=time.perf_counter();m=Envelope([None]*24,enriched,cache_sources=25)
        bds=[m.bounds(i,i+1) for i in range(24)]
        tgraph+=time.perf_counter()-tick
        tick=time.perf_counter();dist=native(m);tnative+=time.perf_counter()-tick
        for i,(l,u) in enumerate(bds):
            v=x[i];ql,qu=m0.bounds(i,i+1); nq+=1
            # 100 is an illustrative fixed citywide hourly-count threshold, not a recommendation.
            assert ql<=l<=v<=u<=qu
            assert (l,u)==(-dist[i+1,i],dist[i,i+1]);solved+=1
            wid.append(u-l);wid0.append(qu-ql);sd+=u-l<qu-ql
            nt+=bool(u<100 or l>=100);nd+=bool(qu<100 or ql>=100);exact+=l==u
            est=sum(x[(i//6)*6:(i//6+1)*6])/6
            naivebad+=bool((est>=100)!=(v>=100))
            if not examples and (est>=100)!=(v>=100) and (u<100 or l>=100):
                witnesses=[m.witness(i,i+1,j) for j in ['lower','upper']]
                for vv,w in zip([l,u],witnesses):witness_ok(m,i,i+1,vv,w)
                examples.append(dict(date=d,hour=i,actual=v,uniform=est,plain=[ql,qu],with_overlap=[l,u]))
            if di<10 and i in (0,7,11,17,23):
                tick=time.perf_counter();lb=lp(enriched,i,i+1);tlp+=time.perf_counter()-tick
                assert np.allclose(lb,[l,u],atol=1e-8,rtol=0);nlp+=1
    return dict(input_sha256=checksum,numpy=np.__version__,scipy=scipy.__version__,days_received=nraw,complete_days=len(days),queries=nq,all_hidden_counts_contained=True,exact_bounds_with_overlap=exact,native_scipy_fw_matches=solved,highs_lp_bound_pairs=nlp,
                strictly_narrower=sd,median_width_plain=stats.median(wid0),median_width_overlap=stats.median(wid),mean_width_plain=stats.mean(wid0),mean_width_overlap=stats.mean(wid),threshold=100,disjoint_decidable=nd,overlap_decidable=nt,uniform_disagrees_with_actual=naivebad,example=examples,seconds_python_compile_and_bounds=tgraph,seconds_scipy_from_compiled_model_to_dense_apsp=tnative,seconds_scipy_50_lp_pairs_with_rebuild=tlp)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('zip');a=p.parse_args()
    print(json.dumps(bench(a.zip),indent=2))
