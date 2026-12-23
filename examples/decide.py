"""A toy count threshold, not an estimate of a hidden observation."""
from interval_envelope import Envelope

# A service emitted 8 events across bins 0–2, and only 3 across bins 1–3.
m = Envelope([None] * 4, [(0, 3, 8, 8), (1, 4, 3, 3)])
lo, hi = m.bounds(0, 1)
assert (lo, hi) == (5, 8)
assert sum(m.witness(0, 1, "lower")[:1]) == lo
assert sum(e.limit for e in m.proof(0, 1, "lower")) == -lo
print(f"Bin 0 contained at least 5 events, but the exact count is unknown: [{lo}, {hi}].")
