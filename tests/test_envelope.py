import json
import unittest
from pathlib import Path
from interval_envelope import Envelope, Infeasible

class Envelopes(unittest.TestCase):
    def test_independent_exhaustive(self):
        cases=json.loads(Path(__file__).with_name("exhaustive.json").read_text())
        for ix,c in enumerate(cases):
            with self.subTest(case=ix):
                facts=[(a,b,k,k) for a,b,k in c["totals"]]
                if not c["feasible"]:
                    with self.assertRaises(Infeasible) as cm:
                        Envelope(c["caps"],facts)
                    ring=cm.exception.cycle
                    self.assertLess(sum(e.limit for e in ring),0)
                    self.assertTrue(all(x.b==y.a for x,y in zip(ring,ring[1:]+ring[:1])))
                    continue
                m=Envelope(c["caps"],facts)
                for a,b,lo,hi in c["queries"]:
                    self.assertEqual(m.bounds(a,b),(lo,hi))
                    for side,val in (("lower",lo),("upper",hi)):
                        path=m.proof(a,b,side); self.assertIsNotNone(path)
                        self.assertTrue(all(e in m.edges for e in path))
                        self.assertTrue(all(x.b==y.a for x,y in zip(path,path[1:])))
                        self.assertEqual((path[0].a,path[-1].b,sum(e.limit for e in path)),
                                         (a,b,val) if side=="upper" else (b,a,-val))
                        w=m.witness(a,b,side)
                        self.assertEqual(sum(w[a:b]),val)
                        self.assertTrue(all(0<=t<=cap for t,cap in zip(w,c["caps"])))
                        self.assertTrue(all(sum(w[x:y])==k for x,y,k,_ in facts))

    def test_unbounded_large_integer(self):
        k=2**80+13
        m=Envelope([None,None,None],[(0,1,k,k),(1,2,0,2)])
        self.assertEqual(m.bounds(0,2),(k,k+2))
        self.assertEqual(m.bounds(0,3),(k,None))
        self.assertIsNone(m.proof(0,3,"upper"))
        with self.assertRaises(ValueError): m.witness(0,3,"upper")

    def test_validation(self):
        for caps in ([1.1],[True],[],[-1]):
            with self.assertRaises((ValueError,TypeError)): Envelope(caps)
        with self.assertRaises(ValueError): Envelope([1],[(0,2,0,0)])
        with self.assertRaises(TypeError): Envelope([1],[(0,1,0,0.25)])
        with self.assertRaises(ValueError): Envelope([1]).bounds(0,0)
        with self.assertRaises(ValueError): Envelope([1]).proof(0,1,'bogus')

    def test_ranged_constraints_against_enumeration(self):
        import itertools
        import random
        rng=random.Random(4281)
        for _ in range(128):
            n=rng.randint(2,5); caps=[rng.randint(0,3) for _ in range(n)]
            facts=[]
            for _ in range(rng.randrange(8)):
                a=rng.randrange(n); b=rng.randint(a+1,n)
                lo=rng.choice([None,rng.randrange(8)]); hi=rng.choice([None,rng.randrange(8)])
                facts.append((a,b,lo,hi))
            pool=[x for x in itertools.product(*(range(c+1) for c in caps))
                  if all((lo is None or lo<=sum(x[a:b])) and (hi is None or sum(x[a:b])<=hi)
                         for a,b,lo,hi in facts)]
            if not pool:
                with self.assertRaises(Infeasible): Envelope(caps,facts)
                continue
            m=Envelope(caps,facts)
            for a in range(n):
                for b in range(a+1,n+1):
                    vals=[sum(x[a:b]) for x in pool]
                    self.assertEqual(m.bounds(a,b),(min(vals),max(vals)))
