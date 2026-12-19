"""Benchmark B (undesigned): random integer polynomials, exact ground truth.

Nothing here is tuned against a baseline. Coefficients are uniform, degree 3-9, boxes are random
rational intervals. Ground truth is the exact worst deviation (critical points found with
50-digit root finding, margins of at least 1 %), then the tolerance sigma is set at a fixed
factor of it so that about half of the instances are borderline-trustworthy.
"""
import random
from fractions import Fraction as Q

import mpmath as mp
import numpy as np

from numtrust import Claim, Problem, parse
from floats import feval

mp.mp.dps = 50
TAU = Q(1, 10**6)
FACTORS = (Q(1, 2), Q(9, 10), Q(99, 100), Q(101, 100), Q(11, 10), Q(2))


def instance(rng):
    deg = rng.randint(3, 9)
    coef = [rng.randint(-9, 9) for _ in range(deg + 1)]
    coef[-1] = coef[-1] or rng.choice((-3, 2, 5))
    l = Q(rng.randint(-200, 100), 100)
    u = l + Q(rng.randint(60, 300), 100)
    x0 = l + (u - l) * Q(rng.randint(1, 9), 10)
    text = " + ".join(f"({c})*x**{k}" if k else f"({c})" for k, c in enumerate(coef))
    F = lambda x: sum(c * x**k for k, c in enumerate(coef))
    d = [(k) * c for k, c in enumerate(coef)][1:]  # derivative coefficients, low to high
    roots = mp.polyroots(d[::-1], maxsteps=400, extraprec=200) if len(d) > 1 else []
    pts = [mp.mpf(l.numerator) / l.denominator, mp.mpf(u.numerator) / u.denominator]
    pts += [mp.re(r) for r in roots if abs(mp.im(r)) < mp.mpf(10) ** -30
            and l <= Q(str(mp.re(r))) <= u]
    f0 = F(mp.mpf(x0.numerator) / x0.denominator)
    dev = max(abs(sum(c * t**k for k, c in enumerate(coef)) - f0) for t in pts)
    return text, (l, u), x0, F(x0), dev


def build(seed=7, n=300):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        text, (l, u), x0, truth, dev = instance(rng)
        e = parse(text)
        y = Q(float(feval(e, {"x": np.float64(float(x0))}, np.float64)))
        if rng.random() < 0.2:
            y += 50 * TAU
        k = FACTORS[i % len(FACTORS)]
        sigma = Q(str(mp.nstr(dev * mp.mpf(k.numerator) / k.denominator, 30)))
        passes = rng.random() >= 0.15
        floor = Q(round((y - 1 if passes else y + 1) * 10**6), 10**6)
        gt = {"S": k >= 1, "E": abs(y - truth) <= TAU, "C": y - floor >= 0, "D": True}
        out.append((f"margin {float(k):g}x", Problem.build(text, {"x": (l, u)}, {"x": x0}),
                    Claim.build(y, TAU, sigma, [f"y - ({floor})"]), gt))
    return out
