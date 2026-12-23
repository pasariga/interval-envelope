import json,argparse,unittest
from interval_envelope import Envelope,Infeasible
from pathlib import Path
def witness_ok(m,a,b,v,w):
    h=[0]
    for k in w: h.append(h[-1]+k)
    assert h[b]-h[a]==v and all(h[e.b]-h[e.a]<=e.limit for e in m.edges)

def check(m,a,b,lo,hi):
    assert m.bounds(a,b)==(lo,hi)
    for which,s,t,v in [('lower',b,a,-lo),('upper',a,b,hi)]:
        p=m.proof(a,b,which)
        if v is None: assert p is None; continue
        assert p[0].a==s and p[-1].b==t
        assert all(i.b==j.a for i,j in zip(p,p[1:])) and sum(e.limit for e in p)==v
        witness_ok(m,a,b,lo if which=='lower' else hi,m.witness(a,b,which))

def verify_external(path):
    cases=json.loads(Path(path).read_text()); nq=nc=0
    for c in cases:
        try: m=Envelope(c['caps'],[(a,b,k,k) for a,b,k in c['totals']])
        except Infeasible as err:
            ring=err.cycle
            assert not c['feasible'] and sum(e.limit for e in ring)<0 and all(i.b==j.a for i,j in zip(ring,ring[1:]+ring[:1]));nc+=1;continue
        assert c['feasible']
        for a,b,lo,hi in c['queries']: check(m,a,b,lo,hi);nq+=1
    return {'cases':len(cases),'contradictions':nc,'queries':nq,'attainment_witnesses':2*nq}

def checks():
    k=2**57+1; m=Envelope([None,None,None],[(0,1,k,k),(1,2,0,2)],cache_sources=1)
    check(m,0,1,k,k);check(m,0,2,k,k+2);check(m,0,3,k,None)
    # Two separate marginal uppers cannot generally be added.
    m=Envelope([None,None],[(0,2,7,7)]);check(m,0,1,0,7);check(m,1,2,0,7);check(m,0,2,7,7)
    for bad in ([[False]], [[2.7]], [[-1]], [[]]):
        try: Envelope(*bad)
        except (TypeError,ValueError): pass
        else: raise AssertionError(bad)
if __name__=='__main__':
    checks()
    p=argparse.ArgumentParser();p.add_argument('exhaustive',nargs='?');a=p.parse_args()
    print(json.dumps(verify_external(a.exhaustive) if a.exhaustive else {'edge_cases':'pass'}))
