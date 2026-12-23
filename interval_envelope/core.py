"""The cumulative-sum model is a classical system of difference constraints."""
from __future__ import annotations

from collections import OrderedDict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from heapq import heappop, heappush
from operator import index
from typing import Literal

Bound = int | None
Fact = tuple[int, int, Bound, Bound]
Side = Literal["lower", "upper"]


def _integer(x: int) -> int:
    if isinstance(x, bool):
        raise TypeError("expected an integer quantity, not a Boolean")
    return int(index(x))


@dataclass(frozen=True)
class Edge:
    """Source inequality: cumulative[b] - cumulative[a] <= limit."""
    a: int
    b: int
    limit: int
    label: str


class Infeasible(ValueError):
    """The source inequalities conflict; cycle is an ordered negative-sum loop."""

    def __init__(self, cycle: Iterable[Edge]):
        self.cycle = tuple(cycle)
        super().__init__("contradictory cycle: " + " -> ".join(e.label for e in self.cycle))


def _potentials(n: int, edges: Sequence[Edge]) -> list[int]:
    # Bellman-Ford with a zero-cost super-source. Exact Python integer arithmetic.
    h = [0] * n
    pred: list[Edge | None] = [None] * n
    for sweep in range(n):
        changed = None
        # Alternating traversal avoids advancing only one atom per full pass
        # on chronologically ordered chains. Worst-case bound stays O(VE).
        for e in (edges if sweep % 2 == 0 else reversed(edges)):
            candidate = h[e.a] + e.limit
            if candidate < h[e.b]:
                h[e.b] = candidate
                pred[e.b] = e
                changed = e.b
        if changed is None:
            return h
    # A relaxation in pass n proves a negative cycle. Enter it before tracing it.
    assert changed is not None
    node = changed
    for _ in range(n):
        e = pred[node]
        assert e is not None
        node = e.a
    end = node
    cycle = []
    while True:
        e = pred[node]
        assert e is not None
        cycle.append(e)
        node = e.a
        if node == end:
            raise Infeasible(reversed(cycle))


class Envelope:
    """Bounds for a fixed ordered partition.

    caps[i] limits the total in atom i; None means no finite cap is known.
    Each fact is (start, stop, lower, upper) for [start, stop). A None side
    imposes no constraint. Facts label proofs by their zero-based input order.
    All quantities are in the same indivisible unit. Source times/units and the
    partition must be normalized by the caller. Use separate instances per thread.
    """

    def __init__(self, caps: Iterable[Bound], facts: Iterable[Fact] = (), *,
                 cache_sources: int = 8):
        caps = tuple(None if c is None else _integer(c) for c in caps)
        if not caps or any(c is not None and c < 0 for c in caps):
            raise ValueError("caps must describe one or more nonnegative atoms")
        self._n = len(caps)
        self._cache_sources = _integer(cache_sources)
        if self._cache_sources < 0:
            raise ValueError("cache_sources cannot be negative")
        edges: list[Edge] = []
        for i, cap in enumerate(caps):
            edges.append(Edge(i + 1, i, 0, f"nonnegative[{i}]"))
            if cap is not None:
                edges.append(Edge(i, i + 1, cap, f"cap[{i}]"))
        for k, (a, b, lo, hi) in enumerate(facts):
            a, b = self._pair(a, b)
            if hi is not None:
                edges.append(Edge(a, b, _integer(hi), f"fact[{k}].hi"))
            if lo is not None:
                edges.append(Edge(b, a, -_integer(lo), f"fact[{k}].lo"))
        self._edges = tuple(edges)
        self._h = _potentials(self.n + 1, self.edges)
        self._adj: list[list[tuple[Edge, int]]] = [[] for _ in self._h]
        for e in edges:
            self._adj[e.a].append((e, e.limit + self._h[e.a] - self._h[e.b]))
        self._memo: OrderedDict[int, tuple[list[Bound], list[Edge | None]]] = OrderedDict()

    @property
    def n(self) -> int:
        """Number of atomic bins."""
        return self._n

    @property
    def edges(self) -> tuple[Edge, ...]:
        """Normalized input inequalities including implicit nonnegativity."""
        return self._edges

    def _pair(self, a: int, b: int) -> tuple[int, int]:
        a, b = _integer(a), _integer(b)
        if not 0 <= a < b <= self.n:
            raise ValueError("expected 0 <= start < stop <= n")
        return a, b

    def _search(self, source: int) -> tuple[list[Bound], list[Edge | None]]:
        if source in self._memo:
            self._memo.move_to_end(source)
            return self._memo[source]
        d: list[Bound] = [None] * (self.n + 1)
        pred: list[Edge | None] = [None] * len(d)
        d[source] = 0
        heap = [(0, source)]
        while heap:
            cost, i = heappop(heap)
            if cost != d[i]:
                continue
            for e, weight in self._adj[i]:
                new = cost + weight
                old = d[e.b]
                if old is None or new < old:
                    d[e.b] = new
                    pred[e.b] = e
                    heappush(heap, (new, e.b))
        if self._cache_sources:
            self._memo[source] = (d, pred)
            if len(self._memo) > self._cache_sources:
                self._memo.popitem(last=False)
        return d, pred

    def _limit(self, a: int, b: int) -> Bound:
        distance = self._search(a)[0][b]
        return None if distance is None else distance - self._h[a] + self._h[b]

    def bounds(self, a: int, b: int) -> tuple[int, Bound]:
        """Attainable marginal minimum and maximum; None means unbounded above."""
        a, b = self._pair(a, b)
        neg_lower = self._limit(b, a)
        assert neg_lower is not None  # every atom is nonnegative
        return -neg_lower, self._limit(a, b)

    def witness(self, a: int, b: int, which: Side) -> tuple[int, ...]:
        """A complete feasible allocation attaining the requested finite extremum."""
        a, b = self._pair(a, b)
        if which not in ("lower", "upper"):
            raise ValueError("which must be 'lower' or 'upper'")
        lo, hi = self.bounds(a, b)
        value = lo if which == "lower" else hi
        if value is None:
            raise ValueError("unbounded upper endpoint has no finite witness")
        fixed = Edge(a, b, value, "attain.hi"), Edge(b, a, -value, "attain.lo")
        h = _potentials(self.n + 1, self.edges + fixed)
        return tuple(y - x for x, y in zip(h, h[1:]))

    def proof(self, a: int, b: int, which: Side) -> tuple[Edge, ...] | None:
        """A chain of input inequalities; None for an unbounded upper endpoint.

        Chain limits sum to the upper bound or the negative of the lower bound.
        A proof is sufficient, not necessarily the shortest in edge count.
        """
        a, b = self._pair(a, b)
        if which == "lower":
            a, b = b, a
        elif which != "upper":
            raise ValueError("which must be 'lower' or 'upper'")
        d, pred = self._search(a)
        if d[b] is None:
            return None
        path = []
        while b != a:
            e = pred[b]
            assert e is not None
            path.append(e)
            b = e.a
        return tuple(reversed(path))
