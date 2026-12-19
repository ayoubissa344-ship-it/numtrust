"""Differential soundness fuzzing: random expressions, enclosures against 80-digit point values.

Both kernels (numtrust's rational interval kernel and mpmath.iv) must contain every sampled value.
"""
from __future__ import annotations

import random
from fractions import Fraction as Q

import mpmath as mp

from numtrust import DomainViolation, Interval
from numtrust.expr import Expr, enclose

mp.mp.dps = 80


def random_expr(rng, depth, names):
    if depth == 0 or rng.random() < 0.18:
        if rng.random() < 0.6:
            return Expr("var", value=rng.choice(names))
        return Expr("const", value=Q(rng.randint(-30, 30), rng.choice((1, 2, 4, 10))))
    op = rng.choice(("add", "sub", "mul", "mul", "div", "pow", "neg", "sqrt"))
    a = random_expr(rng, depth - 1, names)
    if op == "neg":
        return Expr("neg", (a,))
    if op == "pow":
        return Expr("pow", (a,), rng.randint(0, 4))
    if op == "sqrt":
        return Expr("sqrt", (a,))
    return Expr(op, (a, random_expr(rng, depth - 1, names)))


def point_value(e, env):
    """Reference value with 80 digits, or None when undefined at this point."""
    op = e.op
    if op == "const":
        return mp.mpf(e.value.numerator) / e.value.denominator
    if op == "var":
        return env[e.value]
    a = point_value(e.args[0], env)
    if a is None:
        return None
    if op == "neg":
        return -a
    if op == "pow":
        return a ** e.value
    if op == "sqrt":
        return mp.sqrt(a) if a >= 0 else None
    b = point_value(e.args[1], env)
    if b is None:
        return None
    if op == "add":
        return a + b
    if op == "sub":
        return a - b
    if op == "mul":
        return a * b
    return None if b == 0 else a / b


def run(trials=400, points=12, seed=11, depth=4):
    from numtrust import independent as ind
    rng = random.Random(seed)
    names = ("x", "y")
    checked = viol_native = viol_mp = skipped = 0
    tol = mp.mpf(10) ** -50
    for _ in range(trials):
        e = random_expr(rng, depth, names)
        box = {}
        for v in names:
            a, b = sorted(Q(rng.randint(-300, 300), 100) for _ in range(2))
            box[v] = (a, b)
        ib = {v: Interval(*b) for v, b in box.items()}
        try:
            R = enclose(e, ib, True, None, True)
        except DomainViolation:
            skipped += 1
            continue
        try:
            from mpmath import iv
            iv.prec = 120
            Rm = ind._enclose(e, box, True, True)
        except (ind._Reject, ZeroDivisionError, ArithmeticError):
            Rm = None
        for _ in range(points):
            p = {v: box[v][0] + (box[v][1] - box[v][0]) * Q(rng.randint(0, 64), 64) for v in names}
            env = {v: mp.mpf(q.numerator) / q.denominator for v, q in p.items()}
            val = point_value(e, env)
            if val is None:
                continue
            checked += 1
            lo, hi = mp.mpf(R.lo.numerator) / R.lo.denominator, mp.mpf(R.hi.numerator) / R.hi.denominator
            slack = tol * (1 + abs(val))
            viol_native += not (lo - slack <= val <= hi + slack)
            if Rm is not None:
                lo, hi = (mp.mpf(q.numerator) / q.denominator for q in Rm)
                viol_mp += not (lo - slack <= val <= hi + slack)
    return {"expressions": trials, "point_checks": checked, "skipped_undefined": skipped,
            "violations_native": viol_native, "violations_mpmath_kernel": viol_mp}
