import json
from interval_envelope import Envelope, Infeasible
M=2**80+13
model=Envelope([None,None,4],[(0,2,M,M),(1,2,7,11)])
assert model.bounds(0,1)==(M-11,M-7)
assert model.bounds(0,3)==(M,M+4)
large=[]
for a,b in [(0,1),(1,2),(0,3)]:
    lo,hi=model.bounds(a,b)
    for which,v in [('lower',lo),('upper',hi)]:
        ws=model.witness(a,b,which)
        assert all(x>=0 for x in ws) and ws[2]<=4
        assert ws[0]+ws[1]==M and 7<=ws[1]<=11
        assert sum(ws[a:b])==v
        p=model.proof(a,b,which)
        assert all(x.b==y.a for x,y in zip(p,p[1:]))
        assert sum(e.limit for e in p)==v*(1 if which=='upper' else -1)
        large.append((a,b,which,v))
open_=Envelope([None,None],[(0,1,3,None)])
assert open_.bounds(0,2)==(3,None)
assert open_.proof(0,2,'upper') is None
assert open_.witness(0,2,'lower')==(3,0)
try: open_.witness(0,2,'upper')
except ValueError: pass
else: raise AssertionError('unbounded upper has no finite witness')
try: Envelope([None,None],[(1,2,1,None),(0,2,None,0)])
except Infeasible as e:
    assert all(x.b==y.a for x,y in zip(e.cycle,e.cycle[1:]+e.cycle[:1]))
    assert sum(x.limit for x in e.cycle)<0
else: raise AssertionError('contradiction not caught')
print(json.dumps({'n_large_extrema':len(large),'integer_base':str(M),'large_exact':True,'unbounded_proved_as_unknown_upper':True,'cycle_verified':True}))
