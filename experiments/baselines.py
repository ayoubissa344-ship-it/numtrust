"""Every method compared in the paper, behind one interface.

Each method maps (problem, claim) to ``"accept"``, ``"reject"`` or ``"unknown"``.
Heuristics never say ``"unknown"``; sound methods may.
"""
from __future__ import annotations

import signal
from fractions import Fraction as Q

import numpy as np

from floats import feval
from numtrust import certify
from numtrust.expr import Expr

BUDGET = 2000  # box budget shared by every bisection-based method

# ----------------------------------------------------------------------------- helpers

def _names(p):
    return sorted(p.box)


def _f64(p, point):
    return feval(p.f, point, np.float64)


def _x0(p):
    return {k: np.float64(float(v)) for k, v in p.x0.items()}


def _inv_ok(c):
    return all(float(feval(i, {"y": np.float64(float(c.y))}, np.float64)) >= 0 for i in c.invariants)


def _agree(p, c):
    """Finite; float32 and float64 agree within tau; reported y matches the recomputed value
    within tau; declared invariants hold. Returns the float64 value or None."""
    v64 = _f64(p, _x0(p))
    if not np.isfinite(v64):
        return None
    v32 = feval(p.f, {k: np.float32(v) for k, v in _x0(p).items()}, np.float32)
    ok = (bool(abs(float(v32) - float(v64)) <= float(c.tau))
          and abs(float(c.y) - float(v64)) <= float(c.tau) and _inv_ok(c))
    return float(v64) if ok else None


def _grid_points(p, per_axis):
    axes = [np.linspace(float(p.box[v][0]), float(p.box[v][1]), per_axis) for v in _names(p)]
    mesh = np.meshgrid(*axes, indexing="ij")
    return {v: m.ravel() for v, m in zip(_names(p), mesh)}


def _spread(p, pts, v0):
    vals = _f64(p, pts)
    if not np.all(np.isfinite(vals)):
        return np.inf
    return float(np.max(np.abs(vals - v0)))


# ------------------------------------------------------------------------ heuristics

def run_and_trust(p, c):
    return "accept" if np.isfinite(_f64(p, _x0(p))) else "reject"


def precision_agreement(p, c):
    return "accept" if _agree(p, c) is not None else "reject"


def dense_grid(p, c):
    v0 = _agree(p, c)
    if v0 is None:
        return "reject"
    per_axis = {1: 101, 2: 31, 3: 11}.get(len(p.box), 5)
    return "accept" if _spread(p, _grid_points(p, per_axis), v0) <= float(c.sigma) else "reject"


def sobol_sampling(p, c, n=1024):
    from scipy.stats import qmc
    v0 = _agree(p, c)
    if v0 is None:
        return "reject"
    names = _names(p)
    lo = np.array([float(p.box[v][0]) for v in names])
    hi = np.array([float(p.box[v][1]) for v in names])
    u = qmc.Sobol(d=len(names), scramble=True, seed=0).random(n)
    pts = lo + u * (hi - lo)
    corners = np.array(np.meshgrid(*[[a, b] for a, b in zip(lo, hi)], indexing="ij")).reshape(len(names), -1).T
    pts = np.vstack([pts, corners])
    env = {v: pts[:, i] for i, v in enumerate(names)}
    return "accept" if _spread(p, env, v0) <= float(c.sigma) else "reject"


def global_optimiser(p, c):
    """Differential evolution looking for the worst deviation (a testing-tool style attack)."""
    from scipy.optimize import differential_evolution
    v0 = _agree(p, c)
    if v0 is None:
        return "reject"
    names = _names(p)
    bounds = [(float(p.box[v][0]), float(p.box[v][1])) for v in names]

    def neg_dev(X):  # vectorised: X has shape (dim, population)
        env = {v: X[i] for i, v in enumerate(names)}
        vals = _f64(p, env)
        dev = np.abs(vals - v0)
        return -np.where(np.isfinite(dev), dev, 1e300)

    res = differential_evolution(neg_dev, bounds, seed=0, maxiter=60, popsize=20, tol=0,
                                 polish=False, vectorized=True, updating="deferred")
    return "accept" if -res.fun <= float(c.sigma) else "reject"


# ---------------------------------------------------------------------- CAS baseline

class _Timeout(Exception):
    pass


def _alarm(_signum, _frame):
    raise _Timeout()


def computer_algebra(p, c, seconds=3):
    """SymPy: critical points + continuous domain on one variable. Abstains on failure/timeout."""
    import sympy as sp
    if len(p.box) != 1:
        return "unknown"
    (name,) = p.box
    x = sp.Symbol(name, real=True)
    lo, hi = (sp.Rational(v.numerator, v.denominator) for v in p.box[name])

    def to_sympy(e: Expr, y=None):
        op = e.op
        if op == "const":
            return sp.Rational(e.value.numerator, e.value.denominator)
        if op == "var":
            return x if e.value == name else y
        a = to_sympy(e.args[0], y)
        if op == "neg":
            return -a
        if op == "pow":
            return a ** e.value
        if op == "sqrt":
            return sp.sqrt(a)
        b = to_sympy(e.args[1], y)
        return {"add": a + b, "sub": a - b, "mul": a * b, "div": a / b}[op]

    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(seconds)
    try:
        f = to_sympy(p.f)
        rng = sp.Interval(lo, hi)
        from sympy.calculus.util import continuous_domain
        if continuous_domain(f, x, rng) != rng:
            return "reject"
        x0 = sp.Rational(p.x0[name].numerator, p.x0[name].denominator)
        f0 = sp.N(f.subs(x, x0), 60)
        y = sp.Rational(c.y.numerator, c.y.denominator)
        if abs(y - f0) > sp.Rational(c.tau.numerator, c.tau.denominator):
            return "reject"
        for inv in c.invariants:
            if sp.N(to_sympy(inv, y), 60) < 0:
                return "reject"
        crit = sp.solveset(sp.diff(f, x), x, rng)
        if crit == sp.S.EmptySet:
            crit = sp.FiniteSet()
        if not isinstance(crit, sp.FiniteSet):
            return "unknown"
        cands = [lo, hi] + list(crit)
        dev = max(abs(sp.N(f.subs(x, t), 60) - f0) for t in cands)
        return "accept" if dev <= sp.Rational(c.sigma.numerator, c.sigma.denominator) else "reject"
    except _Timeout:
        return "unknown"
    except Exception:
        return "unknown"
    finally:
        signal.alarm(0)


# ----------------------------------------------- mpmath.iv: an established interval library

def mpmath_interval(p, c, budget=None, bisect=True):
    """Same decision problem, solved with ``mpmath.iv`` and plain bisection (no mean-value form)."""
    from mpmath import iv
    from numtrust import independent as ind
    budget = BUDGET if budget is None else budget
    from collections import deque
    saved, iv.prec = iv.prec, 120
    try:
        env0 = {v: ind._q(x) for v, x in p.x0.items()}
        try:
            F0 = ind._bounds(ind._eval(p.f, env0))
        except (ind._Reject, ZeroDivisionError, ArithmeticError):
            return "unknown"
        lo0, hi0 = F0
        if abs(c.y - lo0) > c.tau and abs(c.y - hi0) > c.tau and (c.y < lo0 - c.tau or c.y > hi0 + c.tau):
            return "reject"
        if max(abs(c.y - lo0), abs(c.y - hi0)) > c.tau:
            return "unknown"
        yv = {"y": ind._q(c.y)}
        for inv in c.invariants:
            try:
                g = ind._bounds(ind._eval(inv, yv))
            except (ind._Reject, ZeroDivisionError, ArithmeticError):
                return "reject"
            if g[1] < 0:
                return "reject"
            if g[0] < 0:
                return "unknown"
        root = {v: tuple(b) for v, b in p.box.items()}
        queue, examined = deque([root]), 0
        unresolved = False
        while queue:
            if examined >= budget or not bisect and examined >= 1:
                unresolved = True
                break
            box = queue.popleft()
            examined += 1
            try:
                R = ind._enclose(p.f, box, False)
                if R[0] >= hi0 - c.sigma and R[1] <= lo0 + c.sigma:
                    continue
            except (ind._Reject, ZeroDivisionError, ArithmeticError):
                pass
            for pick in (0, 1):  # exact counterexample at the two corners
                pt = {v: ind._q(b[pick]) for v, b in box.items()}
                try:
                    val = ind._bounds(ind._eval(p.f, pt))
                except (ind._Reject, ZeroDivisionError, ArithmeticError):
                    if all(b[0] == b[1] for b in box.values()):
                        return "reject"
                    if pick == 0 and len(p.box) == 1:
                        # a point that is provably undefined refutes D
                        if any(b[0] == b[1] for b in box.values()):
                            return "reject"
                    continue
                if val[0] > hi0 + c.sigma or val[1] < lo0 - c.sigma:
                    return "reject"
            if all(b[0] == b[1] for b in box.values()):
                unresolved = True
                continue
            w = {v: (b[1] - b[0]) / (root[v][1] - root[v][0]) if root[v][1] != root[v][0] else Q(0)
                 for v, b in box.items()}
            v = max(sorted(box), key=lambda k: w[k])
            m = (box[v][0] + box[v][1]) / 2
            queue.append({**box, v: (box[v][0], m)})
            queue.append({**box, v: (m, box[v][1])})
        return "unknown" if unresolved or queue else "accept"
    finally:
        iv.prec = saved


# ---------------------------------------------------------------- numtrust variants

def _nt(p, c, **kw):
    r = certify(p, c, **kw)
    return {"CERTIFIED": "accept", "REFUTED": "reject", "UNKNOWN": "unknown"}[r.status], r


def nt_one_box(p, c):
    return _nt(p, c, budget=1, mean_value=False, monotone=False)[0]


def nt_bisect(p, c):
    return _nt(p, c, budget=BUDGET, mean_value=False, monotone=False)[0]


def nt_meanvalue(p, c):
    return _nt(p, c, budget=BUDGET, monotone=False)[0]


def nt_full(p, c):
    return _nt(p, c, budget=BUDGET, monotone=True)[0]


# (key, label, family, sound-by-construction?, applicable dims)
METHODS = [
    ("trust", "Run and trust", "heuristic", False, run_and_trust),
    ("agree", "float32 / float64 agreement", "heuristic", False, precision_agreement),
    ("grid", "Dense grid", "heuristic", False, dense_grid),
    ("sobol", "Sobol sampling (1k)", "heuristic", False, sobol_sampling),
    ("optim", "Global optimiser (DE)", "heuristic", False, global_optimiser),
    ("cas", "SymPy critical points", "exact", True, computer_algebra),
    ("mpiv", "mpmath.iv bisection", "interval", True, mpmath_interval),
    ("nt1", "numtrust, one box", "interval", True, nt_one_box),
    ("ntb", "numtrust, bisection", "interval", True, nt_bisect),
    ("ntf", "numtrust, + mean-value", "interval", True, nt_meanvalue),
    ("ntm", "numtrust, full (+ monotone)", "interval", True, nt_full),
]
