"""Benchmark C (multivariate): 2 and 3 variables, five families, analytic ground truth.

Every family is built so that the worst deviation sits at a vertex or at a known interior point:
multilinear functions attain extrema at vertices; the spike is a function of squared distance;
the cancellation and sqrt families are sums of monotone one-variable terms.
"""
import random
from decimal import Decimal, getcontext
from fractions import Fraction as Q
from itertools import product

import numpy as np

from numtrust import Claim, Problem, parse
from floats import feval

getcontext().prec = 80
TAU = Q(1, 10**6)
FAMILIES = ("multilinear", "spike", "cancel", "pole", "sqrt")


def num(q):
    d = Decimal(q.numerator) / Decimal(q.denominator)
    s = format(d, "f")
    assert Q(s) == q
    return f"({s})"


def g(rng, lo, hi, den=100):
    return Q(rng.randint(lo * den, hi * den), den)


def dec(q):
    return Decimal(q.numerator) / Decimal(q.denominator)


def instance(rng, fam, n):
    names = "xyz"[:n]
    box = {}
    for v in names:
        l = g(rng, -2, 1)
        box[v] = (l, l + g(rng, 1, 3))
    x0 = {v: box[v][0] + (box[v][1] - box[v][0]) * Q(rng.randint(2, 8), 10) for v in names}
    corners = list(product(*[box[v] for v in names]))
    D, dev = True, None
    if fam == "multilinear":
        a, b = g(rng, -3, 3), [g(rng, -3, 3) for _ in names]
        mono = " * ".join(names)
        f = f"{num(a)}*{mono} + " + " + ".join(f"{num(bi)}*{v}" for bi, v in zip(b, names))
        F = lambda p: a * _prod(p) + sum(bi * pi for bi, pi in zip(b, p))
        dev = max(abs(F(c) - F(tuple(x0[v] for v in names))) for c in corners)
    elif fam == "spike":
        M = Q(10 ** rng.randint(2, 4))
        c = {v: box[v][0] + (box[v][1] - box[v][0]) * Q(rng.randint(1, 99), 100) for v in names}
        c = {v: Q(round(c[v] * 1000), 1000) for v in names}
        c = {v: min(max(c[v], box[v][0]), box[v][1]) for v in names}
        sq = " + ".join(f"({v} - {num(c[v])})**2" for v in names)
        f = f"1/(1 + {num(M)}*({sq}))"
        F = lambda p: 1 / (1 + M * sum((pi - c[v]) ** 2 for pi, v in zip(p, names)))
        pts = corners + [tuple(c[v] for v in names)]
        dev = max(abs(F(q) - F(tuple(x0[v] for v in names))) for q in pts)
    elif fam == "cancel":
        K = Q(10 ** rng.randint(9, 17))
        s = [g(rng, 1, 3) for _ in names]
        f = " + ".join(f"(({v} + {num(K)}) - {num(K)})*{num(si)}" for v, si in zip(names, s))
        F = lambda p: sum(si * pi for si, pi in zip(s, p))
        dev = max(abs(F(c) - F(tuple(x0[v] for v in names))) for c in corners)
    elif fam == "pole":
        v_pole = names[-1]
        l, u = box[v_pole]
        inside = rng.random() < 0.5
        r = (l + (u - l) * Q(rng.randint(1, 96), 97)) if inside else u + g(rng, 1, 3)
        r = Q(round(r * 1000), 1000)
        if r == x0[v_pole]:
            r += Q(1, 1000)
        a = g(rng, 1, 3)
        f = f"({names[0]} + {num(a)})/({v_pole} - {num(r)})"
        F = lambda p: (p[0] + a) / (p[-1] - r)
        D = not (l <= r <= u)
        dev = max(abs(F(c) - F(tuple(x0[v] for v in names))) for c in corners) if D else None
    else:  # sqrt
        l = box[names[0]][0]
        inside = rng.random() < 0.5
        c = (l + (x0[names[0]] - l) / 2) if inside else l - g(rng, 1, 2)
        c = Q(round(c * 10000), 10000)
        if c >= x0[names[0]]:
            c = x0[names[0]] - Q(1, 10000)
        k = [g(rng, 0, 2) for _ in names]
        f = f"sqrt({names[0]} - {num(c)}) + " + " + ".join(f"{num(ki)}*{v}" for ki, v in zip(k, names))
        D = l >= c
        sq = lambda t: Q(str(dec(t - c).sqrt()))
        F = lambda p: sq(p[0]) + sum(ki * pi for ki, pi in zip(k, p))
        corners2 = list(product(*[((max(box[v][0], c), box[v][1]) if i == 0 else box[v])
                                  for i, v in enumerate(names)]))
        dev = max(abs(F(q) - F(tuple(x0[v] for v in names))) for q in corners2)
    return f, box, x0, F(tuple(x0[v] for v in names)), D, dev


def _prod(p):
    out = Q(1)
    for t in p:
        out *= t
    return out


def build(seed=2027, per_family=30, dims=(2, 3)):
    rng = random.Random(seed)
    out = []
    for n in dims:
        for fam in FAMILIES:
            for _ in range(per_family):
                f, box, x0, truth, D, dev = instance(rng, fam, n)
                e = parse(f)
                y = Q(float(feval(e, {k: np.float64(float(v)) for k, v in x0.items()}, np.float64)))
                if rng.random() < 0.2:
                    y += 50 * TAU
                sigma = Q(10) if dev is None else Q(round(dev * Q(rng.choice((50, 90, 110, 200)), 100) * 10**9), 10**9)
                passes = rng.random() >= 0.15
                floor = Q(round((y - 1 if passes else y + 1) * 10**6), 10**6)
                gt = {"S": dev is not None and dev <= sigma, "E": abs(y - truth) <= TAU,
                      "C": y - floor >= 0, "D": D}
                out.append((f"{fam}-{n}d", Problem.build(f, box, x0),
                            Claim.build(y, TAU, sigma, [f"y - {num(floor)}"]), gt))
    return out
