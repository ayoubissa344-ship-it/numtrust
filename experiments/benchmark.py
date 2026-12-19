"""Benchmark A (designed): five families, ground truth derived analytically, not by the certifier."""
import random
from decimal import Decimal, getcontext
from fractions import Fraction as Q

from numtrust import Claim, Problem

getcontext().prec = 80
TAU = Q(1, 10**6)
FAMILIES = ("quadratic", "spike", "pole", "sqrt", "cancel")


def dec(q):
    return Decimal(q.numerator) / Decimal(q.denominator)


def num(q):
    """Exact decimal literal (all generated constants are finite decimals)."""
    s = format(dec(q), "f")
    assert Q(s) == q
    return f"({s})"


def grid(rng, lo, hi):
    return Q(rng.randint(lo * 100, hi * 100), 100)


def instance(rng, family):
    l = grid(rng, -3, 1)
    u = l + grid(rng, 1, 4)
    x0 = l + (u - l) * Q(rng.randint(1, 9), 10)
    D, dev = True, None
    if family == "quadratic":
        a, b, c = grid(rng, -3, 3), grid(rng, -3, 3), grid(rng, -3, 3)
        f = f"{num(a)}*x*x + {num(b)}*x + {num(c)}"
        F = lambda x: a * x * x + b * x + c
        pts = [l, u] + ([-b / (2 * a)] if a and l <= -b / (2 * a) <= u else [])
        dev = max(abs(F(p) - F(x0)) for p in pts)
    elif family == "spike":
        M, c = Q(10 ** rng.randint(4, 7)), l + (u - l) * Q(rng.randint(0, 997), 997)
        c = Q(round(c * 10000), 10000)
        c = min(max(c, l), u)
        f = f"1/(1 + {num(M)}*(x - {num(c)})**2)"
        F = lambda x: 1 / (1 + M * (x - c) ** 2)
        dev = max(abs(F(p) - F(x0)) for p in (l, u, c))
    elif family == "pole":
        inside = rng.random() < 0.5
        r = (l + (u - l) * Q(rng.randint(1, 96), 97)) if inside else u + grid(rng, 1, 3)
        r = Q(round(r * 1000), 1000)
        if r == x0:
            r += Q(1, 1000)
        a = -r + grid(rng, 1, 3)
        f = f"(x + {num(a)})/(x - {num(r)})"
        F = lambda x: (x + a) / (x - r)
        D = not (l <= r <= u)
        dev = max(abs(F(p) - F(x0)) for p in (l, u)) if D else None  # None = unbounded
    elif family == "sqrt":
        inside = rng.random() < 0.5
        c = (l + (x0 - l) / 2) if inside else l - grid(rng, 1, 2)
        c = Q(round(c * 10000), 10000)
        if c >= x0:
            c = x0 - Q(1, 10000)
        k = grid(rng, 0, 2)
        f = f"sqrt(x - {num(c)}) + {num(k)}*x"
        F = lambda x: Q(str(dec(x - c).sqrt())) + k * x
        D = l >= c
        dev = max(abs(F(p) - F(x0)) for p in (max(l, c), u))
    else:  # catastrophic cancellation: exactly s*x, hostile to floating point
        K, s = Q(10 ** rng.randint(9, 19)), grid(rng, 1, 3)
        f = f"((x + {num(K)}) - {num(K)})*{num(s)}"
        F = lambda x: s * x
        dev = max(abs(F(p) - F(x0)) for p in (l, u))
    return f, (l, u), x0, F(x0), D, dev


def reported_value(f, x0):
    """What an ordinary double-precision program would print."""
    from floats import feval
    import numpy as np
    return Q(float(feval(f, {"x": np.float64(float(x0))}, np.float64)))


def build(seed=2026, per_family=100):
    from numtrust import parse
    rng = random.Random(seed)
    out = []
    for family in FAMILIES:
        for i in range(per_family):
            f, (l, u), x0, truth, D, dev = instance(rng, family)
            y = reported_value(parse(f), x0)
            if rng.random() < 0.2:
                y += 50 * TAU
            sigma = Q(10) if dev is None else Q(round(dev * Q(rng.choice((50, 90, 110, 200)), 100) * 10**9), 10**9)
            passes = rng.random() >= 0.15
            floor = Q(round((y - 1 if passes else y + 1) * 10**6), 10**6)
            gt = {"S": dev is not None and dev <= sigma, "E": abs(y - truth) <= TAU,
                  "C": y - floor >= 0, "D": D}
            out.append((family, Problem.build(f, {"x": (l, u)}, {"x": x0}),
                        Claim.build(y, TAU, sigma, [f"y - {num(floor)}"]), gt))
    return out
