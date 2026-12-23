"""Compile a synthetic chronological stream; correctness and wall time, not a benchmark claim."""
from time import perf_counter
from interval_envelope import Envelope
for n in (250, 500, 1000, 10000):
    started=perf_counter()
    m=Envelope([None]*n,((i,i+1,1,1) for i in range(n)))
    elapsed=perf_counter()-started
    assert m.bounds(0,n)==(n,n)
    print(f"{n:>5} bins: {elapsed:.6f}s to compile")
