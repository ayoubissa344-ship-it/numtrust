import json
import os
import sys
import tempfile
import unittest

from numtrust import Claim, Problem, certify, check_certificate
from numtrust.cli import main
from numtrust.witnesses import all_witnesses

try:
    from numtrust.independent import check_certificate_independent as independent
except ImportError:  # optional dependency
    independent = None

HERE = os.path.dirname(__file__)


@unittest.skipIf(independent is None, "mpmath not installed")
class IndependentChecker(unittest.TestCase):
    def setUp(self):
        self.p = Problem.build("x*(1-x)", {"x": (0, 1)}, {"x": "0.5"})
        self.c = Claim.build("0.25", "1e-9", "0.3")
        self.r = certify(self.p, self.c)

    def test_accepts_valid_certificate(self):
        self.assertEqual(self.r.status, "CERTIFIED")
        self.assertTrue(independent(self.p, self.c, self.r.leaves))

    def test_rejects_tampering(self):
        self.assertFalse(independent(self.p, self.c, self.r.leaves[:-1]))
        self.assertFalse(independent(self.p, Claim.build("0.3", "1e-9", "0.3"), self.r.leaves))
        self.assertFalse(independent(self.p, Claim.build("0.25", "1e-9", "0.1"), self.r.leaves))

    def test_rejects_certificate_with_partial_domain(self):
        p = Problem.build(
            "sqrt(x)",
            {"x": (-1, 1)},
            {"x": 1},
        )
        c = Claim.build("1", "0", "1")
        self.assertFalse(independent(p, c, [""]))

    def test_agrees_with_native_checker_on_all_certified_witnesses(self):
        seen = 0
        for _, (p, c) in all_witnesses():
            r = certify(p, c)
            if r.status == "CERTIFIED":
                seen += 1
                self.assertEqual(check_certificate(p, c, r.leaves), independent(p, c, r.leaves))
        self.assertGreaterEqual(seen, 1)

    def test_two_variables(self):
        p = Problem.build("x*y - x**2/4", {"x": (0, 1), "y": (0, 1)}, {"x": "0.5", "y": "0.5"})
        c = Claim.build("0.1875", "1e-9", "1.5")
        r = certify(p, c)
        self.assertEqual(r.status, "CERTIFIED")
        self.assertTrue(independent(p, c, r.leaves))


@unittest.skipIf(independent is None, "mpmath not installed")
class Fuzz(unittest.TestCase):
    def test_no_enclosure_misses_a_point_value(self):
        sys.path.insert(0, os.path.join(HERE, "..", "experiments"))
        import fuzz
        out = fuzz.run(trials=300, points=8, seed=5)
        self.assertGreater(out["point_checks"], 500)
        self.assertEqual(out["violations_native"], 0)
        self.assertEqual(out["violations_mpmath_kernel"], 0)


class GroundTruth(unittest.TestCase):
    """The multivariate benchmark's analytic deviations must dominate dense sampling."""

    def test_benchmark_c_ground_truth(self):
        try:
            import numpy  # noqa: F401
        except ImportError:
            self.skipTest("numpy not installed")
        sys.path.insert(0, os.path.join(HERE, "..", "experiments"))
        import benchmark_nd as bn
        import random
        from fractions import Fraction as Q
        rng = random.Random(3)
        checked = 0
        for fam in bn.FAMILIES:
            for n in (2, 3):
                f, box, x0, truth, D, dev = bn.instance(rng, fam, n)
                if dev is None:
                    continue
                from numtrust import parse
                from numtrust.expr import evaluate
                from numtrust import Interval
                e = parse(f)
                for _ in range(60):
                    pt = {v: Interval.make(box[v][0] + (box[v][1] - box[v][0]) * Q(rng.randint(0, 100), 100))
                          for v in box}
                    try:
                        val = evaluate(e, pt)
                    except Exception:
                        continue
                    sampled = max(abs(val.lo - truth), abs(val.hi - truth))
                    self.assertLessEqual(sampled, dev + Q(1, 10**9))
                    checked += 1
        self.assertGreater(checked, 100)


class Cli(unittest.TestCase):
    def test_version(self):
        with self.assertRaises(SystemExit) as cm:
            main(["--version"])
        self.assertEqual(cm.exception.code, 0)

    @unittest.skipIf(independent is None, "mpmath not installed")
    def test_independent_replay(self):
        spec = os.path.join(HERE, "..", "examples", "certified.json")
        with tempfile.TemporaryDirectory() as d:
            cert = os.path.join(d, "c.json")
            self.assertEqual(main([spec, "--out", cert]), 0)
            self.assertEqual(main([spec, "--check", cert]), 0)
            self.assertEqual(main([spec, "--check", cert, "--independent"]), 0)
            data = json.load(open(cert))
            data["leaves"] = data["leaves"][:-1] or ["0"]
            json.dump(data, open(cert, "w"))
            self.assertEqual(main([spec, "--check", cert, "--independent"]), 1)


if __name__ == "__main__":
    unittest.main()


class MonotoneBound(unittest.TestCase):
    def test_contains_values_and_never_looser(self):
        from fractions import Fraction as Q
        from numtrust import Interval, parse
        from numtrust.expr import enclose
        e = parse("x*(1 - x) + y*y*y - x*y")
        box = {"x": Interval(Q(0), Q(1, 4)), "y": Interval(Q(1, 2), Q(1))}
        mv, mono = enclose(e, box, True, None, False), enclose(e, box, True, None, True)
        self.assertGreaterEqual(mono.lo, mv.lo)
        self.assertLessEqual(mono.hi, mv.hi)
        for i in range(9):
            for j in range(9):
                x, y = Q(i, 36), Q(1, 2) + Q(j, 16)
                v = x * (1 - x) + y**3 - x * y
                self.assertTrue(mono.lo <= v <= mono.hi)

    def test_strictly_tighter_on_a_monotone_box(self):
        from fractions import Fraction as Q
        from numtrust import Interval, parse
        from numtrust.expr import enclose
        e = parse("x*x*x - x*x*x*x + 3*x - y*x")
        box = {"x": Interval(Q(1, 10), Q(1, 5)), "y": Interval(Q(0), Q(1))}
        self.assertLess(enclose(e, box, True, None, True).width, enclose(e, box, True, None, False).width)

    @unittest.skipIf(independent is None, "mpmath not installed")
    def test_certificate_options_roundtrip(self):
        spec = os.path.join(HERE, "..", "examples", "certified.json")
        with tempfile.TemporaryDirectory() as d:
            cert = os.path.join(d, "c.json")
            self.assertEqual(main([spec, "--out", cert]), 0)
            self.assertEqual(json.load(open(cert))["options"], {"mean_value": True, "monotone": True})
            self.assertEqual(main([spec, "--check", cert, "--independent"]), 0)
