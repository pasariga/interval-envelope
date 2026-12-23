# interval-envelope

When two reports count the same nonnegative event stream over overlapping windows, can you tell whether a smaller interval crossed a threshold? You often cannot tell its exact value. This Python library returns the **tightest allowed range** rather than spreading a total evenly across bins. It can show both a chain of facts proving a bound and a concrete allocation attaining it.

Experimental. Python 3.10+, standard library only. Install from a source checkout with `python -m pip install .`. From an offline release wheel, use `python -m pip install --no-index path/to/the.whl`.

```python
from interval_envelope import Envelope

# Four atomic bins; no individual upper caps. The two totals refer to ONE stream.
m = Envelope([None] * 4, [(0, 3, 8, 8), (1, 4, 3, 3)])
m.bounds(0, 1)             # (5, 8)
m.witness(0, 1, "lower")   # one allocation attaining 5; not measured data
m.proof(0, 1, "upper")     # labeled input inequalities whose limits add to 8
```

The first three bins contain 8 altogether. The middle two cannot contain more than the second report's entire total of 3. So the first bin contains at least 5. Both extremes are possible; neither is a point estimate.

## Input and output contract

* Provide an ordered list of atomic bins common to all reports, e.g. the partition made by the union of their boundaries. `caps[i]` is an optional **mass in bin i**, not a rate. A missing cap is `None`, not 0. A gap with no observations must be represented by its own unknown bin.
* `facts` is an iterable of `(start, stop, lower, upper)`. The window is half-open `[start, stop)`. Bounds are inclusive integers; equal values mean an exact total. Use `None` for a missing side. Negative totals for a nonnegative series are infeasible, not silently clamped.
* Every observation must refer to the **same additive, nonnegative quantity**, expressed in the same integer unit, with compatible revisions and time semantics. Do not combine accounts, series, estimated rates, reset counters, or censored/suppressed data as if they were exact totals. The library does not parse timestamps, detect resets, or resolve time zones. For rounded reports, supply justified integer lower/upper bounds, not a pseudo-exact decimal. Do not guess a cap from the evaluation data.
* `bounds(a,b)` returns `(min, max)`; an unbounded maximum is `None`. Two different queries' extrema are **marginal** and need not be attainable together. For the total from two adjacent windows, query their union, do not add their individual extrema.
* `proof` returns source inequalities `C[e.b] - C[e.a] <= e.limit` where `C` is the cumulative mass; the upper path sums to the upper endpoint and the reverse path sums to the **negative** lower endpoint. `witness` returns one full assignment of the bins at the specified extremum. For an unbounded upper endpoint, `proof` returns `None` and `witness` raises `ValueError`.
* Invalid types/endpoints raise `TypeError`/`ValueError`. Contradictory facts/caps raise `Infeasible`; `exc.cycle` is one negative-sum closed chain of input inequalities. Labels refer to zero-based input positions: keep the original order. A conflict is diagnostic, not necessarily a smallest conflict set.

## Why not resample or call a solver?

Ordinary resampling answers a different question: it assumes a profile. A generic LP (e.g. [SciPy/HiGHS](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linprog.html)) also computes extrema and is preferable when you have signed values, arbitrary cross-series constraints, rates of change, or objectives over multiple windows. This library is only an exact-integer, zero-runtime-dependency interface for contiguous sums of one series.

The algorithm is **not new**. Cumulative sums turn interval constraints into a [simple temporal network](https://doi.org/10.1016/0004-3702(91)90006-6). A shortest path between boundaries gives a sharp bound; adding that bound as an equality and finding feasible potentials gives one attaining allocation. Established solvers such as [Logtalk's STN library](https://logtalk3.readthedocs.io/en/latest/libraries/simple_temporal_networks.html) also explain constraint paths. The useful part here is the count-specific Python interface and its checkable output, not a faster shortest-path algorithm.

Construction uses Bellman–Ford (worst case O(VE)); a new source uses binary-heap Dijkstra on reweighted edges (O((V+E) log V)); `cache_sources` defaults to 8 with O(V) memory per cached source. Proofs reuse these paths. A witness is a fresh feasibility solve. Compiling very large partitions can be slow. Dense numeric all-pairs routines may be faster. Do not share a mutable query cache across threads; construct an instance per worker. No distributed/streaming solver or high-volume performance guarantee.

## Reproduce the checks

```sh
python -m unittest discover -s tests -v
python examples/decide.py   # after installing the package
```

The source tree includes exhaustive synthetic fixtures and a [public-data benchmark](evidence/README.md). No source CSV or ZIP is redistributed; the attributed benchmark report includes one observed citywide count and derived statistics. MIT for the original library, tests, and scripts.
