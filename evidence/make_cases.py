"""Small exhaustive fixture oracle, independent of LP or graph code."""
from itertools import product
import json, random
rng=random.Random(6419)
scenarios=[]
for n in range(2,7):
    spans=[(a,b) for a in range(n) for b in range(a+1,n+1)]
    for it in range(12):
        caps=tuple(rng.randrange(0,4) for _ in range(n))
        hidden=tuple(rng.randrange(c+1) for c in caps)
        chosen=rng.sample(spans,k=min(len(spans),rng.randrange(0,n+3)))
        given=[(a,b,sum(hidden[a:b])) for a,b in chosen]
        if it in {3,9} and given:
            a,b,t=given[0]
            given.append((a,b,t+1))
        pool=[x for x in product(*(range(c+1) for c in caps)) if all(sum(x[a:b])==t for a,b,t in given)]
        queries=[(a,b,*[f(sum(x[a:b]) for x in pool) if pool else None for f in (min,max)]) for a,b in spans]
        scenarios.append({"n":n,"caps":caps,"totals":given,"feasible":bool(pool),"queries":queries})
print(json.dumps(scenarios,separators=(',',':')))
