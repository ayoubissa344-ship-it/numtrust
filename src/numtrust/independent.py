"""Independent certificate checker.

``numtrust.certify.check_certificate`` replays a certificate with the same interval
kernel that produced it. This module replays it with a *different* kernel: the
outward-rounded interval arithmetic of `mpmath <https://mpmath.org>`_ (``mpmath.iv``).
Nothing in :mod:`numtrust.interval` is used for arithmetic here.

What is shared with the certifier, and therefore *not* independently checked:

* the parsed expression tree (plain data: operator names and constants),
* the certificate format, which fixes the bisection rule (relatively widest side,
  ties broken by variable name) and the acceptance test of Algorithm 1.

Requires the optional dependency ``mpmath``.
"""
from __future__ import annotations

from fractions import Fraction

try:  # pragma: no cover - exercised implicitly by the tests
    from mpmath import iv
    from mpmath.libmp import to_rational
except ImportError as exc:  # pragma: no cover
    raise ImportError("numtrust.independent needs mpmath: pip install 'numtrust[independent]'") from exc

from .certify import Claim, Problem
from .expr import Expr

PRECISION = 120  # bits; affects completeness of the check, never its soundness


class _Reject(Exception):
    """The kernel cannot prove the required inclusion; the certificate is not accepted."""


def _q(q: Fraction):
    """Interval enclosing the rational ``q``."""
    return iv.mpf(q.numerator) / iv.mpf(q.denominator)


def _hull(lo: Fraction, hi: Fraction):
    a, b = _q(lo)._mpi_[0], _q(hi)._mpi_[1]
    return iv.make_mpf((a, b))


def _exact(raw) -> Fraction:
    p, q = to_rational(raw)
    return Fraction(p, q)


def _bounds(x) -> tuple[Fraction, Fraction]:
    lo, hi = x._mpi_
    return _exact(lo), _exact(hi)


def _eval(e: Expr, env: dict):
    op = e.op
    if op == "const":
        return _q(e.value)
    if op == "var":
        return env[e.value]
    a = _eval(e.args[0], env)
    if op == "neg":
        return -a
    if op == "pow":
        return a ** e.value
    if op == "sqrt":
        lo, _ = _bounds(a)
        if lo < 0:
            raise _Reject("sqrt argument may be negative")
        return iv.sqrt(a)
    b = _eval(e.args[1], env)
    if op == "add":
        return a + b
    if op == "sub":
        return a - b
    if op == "mul":
        return a * b
    lo, hi = _bounds(b)
    if lo <= 0 <= hi:
        raise _Reject("divisor may be zero")
    return a / b


def _grad(e: Expr, env: dict, names: list):
    """Forward-mode derivative enclosure. Returns (value, {name: partial})."""
    zero, one = iv.mpf(0), iv.mpf(1)
    op = e.op
    if op == "const":
        return _q(e.value), {v: zero for v in names}
    if op == "var":
        return env[e.value], {v: (one if v == e.value else zero) for v in names}
    a, da = _grad(e.args[0], env, names)
    if op == "neg":
        return -a, {v: -da[v] for v in names}
    if op == "pow":
        n = e.value
        if n == 0:
            return one, {v: zero for v in names}
        k = iv.mpf(n) * a ** (n - 1)
        return a ** n, {v: k * da[v] for v in names}
    if op == "sqrt":
        lo, _ = _bounds(a)
        if lo <= 0:
            raise _Reject("derivative of sqrt unbounded")
        r = iv.sqrt(a)
        k = one / (iv.mpf(2) * r)
        return r, {v: k * da[v] for v in names}
    b, db = _grad(e.args[1], env, names)
    if op == "add":
        return a + b, {v: da[v] + db[v] for v in names}
    if op == "sub":
        return a - b, {v: da[v] - db[v] for v in names}
    if op == "mul":
        return a * b, {v: da[v] * b + a * db[v] for v in names}
    lo, hi = _bounds(b)
    if lo <= 0 <= hi:
        raise _Reject("divisor may be zero")
    q = a / b
    return q, {v: (da[v] - q * db[v]) / b for v in names}


def _enclose(e: Expr, box: dict[str, tuple[Fraction, Fraction]], mean_value: bool, monotone: bool = False,
             _faces: bool = True):
    env = {v: _hull(lo, hi) for v, (lo, hi) in box.items()}
    natural = _eval(e, env)
    nlo, nhi = _bounds(natural)
    if not (mean_value or monotone) or all(lo == hi for lo, hi in box.values()):
        return nlo, nhi
    try:
        names = list(box)
        _, grad = _grad(e, env, names)
        lo, hi = nlo, nhi
        if mean_value:
            centre = {v: (a + b) / 2 for v, (a, b) in box.items()}
            cenv = {v: _q(c) for v, c in centre.items()}
            mv = _eval(e, cenv)
            for v in names:
                mv = mv + grad[v] * (env[v] - cenv[v])
            mlo, mhi = _bounds(mv)
            lo, hi = max(lo, mlo), min(hi, mhi)
        if monotone and _faces:
            low, high, any_monotone = {}, {}, False
            for v, (a, b) in box.items():
                glo, ghi = _bounds(grad[v])
                if a < b and glo >= 0:
                    low[v], high[v], any_monotone = (a, a), (b, b), True
                elif a < b and ghi <= 0:
                    low[v], high[v], any_monotone = (b, b), (a, a), True
                else:
                    low[v] = high[v] = (a, b)
            if any_monotone:
                flo = _enclose(e, low, mean_value, False, False)[0]
                fhi = _enclose(e, high, mean_value, False, False)[1]
                if flo <= fhi:
                    lo, hi = max(lo, flo), min(hi, fhi)
    except (_Reject, ZeroDivisionError):
        return nlo, nhi
    return lo, hi


def _split_path(root: dict, path: str) -> dict:
    """Re-derive a box from its bisection path (rule fixed by the certificate format)."""
    box = dict(root)
    for bit in path:
        def rel(v):
            w = root[v][1] - root[v][0]
            return (box[v][1] - box[v][0]) / w if w else Fraction(0)
        v = max(sorted(box), key=rel)
        lo, hi = box[v]
        mid = (lo + hi) / 2
        box[v] = (lo, mid) if bit == "0" else (mid, hi)
    return box


def check_certificate_independent(problem: Problem, claim: Claim, leaves: list,
                                  mean_value: bool = True, monotone: bool = True) -> bool:
    """Replay ``leaves`` with the mpmath kernel. ``False`` means *not accepted*."""
    paths = set(leaves)
    if not paths or len(paths) != len(leaves):
        return False
    if any(p[:i] in paths for p in paths for i in range(len(p))):
        return False
    if sum(Fraction(1, 2 ** len(p)) for p in paths) != 1:
        return False
    saved = iv.prec
    iv.prec = PRECISION
    try:
        env0 = {v: _q(x) for v, x in problem.x0.items()}
        F0 = _bounds(_eval(problem.f, env0))
        if max(abs(claim.y - F0[0]), abs(claim.y - F0[1])) > claim.tau:
            return False
        yv = {"y": _q(claim.y)}
        for inv in claim.invariants:
            if _bounds(_eval(inv, yv))[0] < 0:
                return False
        root = {v: (lo, hi) for v, (lo, hi) in problem.box.items()}
        for path in paths:
            lo, hi = _enclose(problem.f, _split_path(root, path), mean_value, monotone)
            if not (lo >= F0[1] - claim.sigma and hi <= F0[0] + claim.sigma):
                return False
        return True
    except (_Reject, ZeroDivisionError, ArithmeticError):
        return False
    finally:
        iv.prec = saved
