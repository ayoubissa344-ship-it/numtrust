import json, os, random, tempfile, unittest
from fractions import Fraction as Q

from numtrust import Claim, Interval, Problem, Verdict, certify, check_certificate, parse
from numtrust.cli import main
from numtrust.expr import enclose, evaluate
from numtrust.witnesses import all_witnesses


class Arithmetic(unittest.TestCase):
    def test_containment_random(self):
        rng = random.Random(1)
        f = parse("(x*x - y)/(y**2 + 1) + sqrt(x**2 + 1) - x**3")
        for _ in range(200):
            box = {}
            for v in "xy":
                a, b = sorted(Q(rng.randint(-300, 300), 100) for _ in range(2))
                box[v] = Interval(a, b)
            R = enclose(f, box)
            p = {v: Interval.make(box[v].lo + box[v].width * Q(rng.randint(0, 16), 16)) for v in "xy"}
            val = evaluate(f, p)
            self.assertLessEqual(R.lo, val.hi)
            self.assertGreaterEqual(R.hi, val.lo)

    def test_parser_rejects_code(self):
        with self.assertRaises(ValueError):
            parse("__import__('os')")


class Certification(unittest.TestCase):
    def test_sixteen_witnesses(self):
        for bits, (p, c) in all_witnesses():
            got = certify(p, c).axes
            want = [Verdict.TRUE if b else Verdict.FALSE for b in bits]
            self.assertEqual([got[a] for a in "SECD"], want, bits)

    def test_certificate_replay_and_tamper(self):
        p = Problem.build("x*(1-x)", {"x": (0, 1)}, {"x": "0.5"})
        c = Claim.build("0.25", "1e-9", "0.3")
        r = certify(p, c)
        self.assertEqual(r.status, "CERTIFIED")
        self.assertTrue(check_certificate(p, c, r.leaves))
        self.assertFalse(check_certificate(p, c, r.leaves[:-1]))
        self.assertFalse(check_certificate(p, Claim.build("0.3", "1e-9", "0.3"), r.leaves))

    def test_budget_gives_abstention_not_acceptance(self):
        p = Problem.build("x*(1-x)", {"x": (0, 1)}, {"x": "0.5"})
        r = certify(p, Claim.build("0.25", 0, "0.2500001"), budget=1, mean_value=False)
        self.assertEqual(r.status, "UNKNOWN")

    def test_rejects_certificate_with_partial_domain(self):
        p = Problem.build(
            "sqrt(x)",
            {"x": (-1, 1)},
            {"x": 1},
        )
        c = Claim.build("1", "0", "1")

        # The empty path represents the entire root box.
        self.assertFalse(check_certificate(p, c, [""]))

    def test_cli_exit_codes(self):
        spec = {"f": "1/x", "box": {"x": [-1, 1]}, "x0": {"x": 1},
                "claim": {"y": 1, "tau": 0, "sigma": 5}}
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.json")
            with open(path, "w") as fh:
                json.dump(spec, fh)
            self.assertEqual(main([path]), 1)


if __name__ == "__main__":
    unittest.main()
