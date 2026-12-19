"""Benchmark D: 114 external expressions (FPBench and FPTaylor corpora), no author-made ground truth.

For each expression we build a reference lower bound ``dev_lb`` on sup |f(x) - f(x0)| from 80-digit evaluation
at scrambled Sobol points, box vertices and differential-evolution candidates. Then each sound method is asked
whether S and D hold at sigma = r * dev_lb for several margins r. This yields three checks that need no
closed-form ground truth:

  soundness  S is never TRUE at r = 0.9 (the sampled deviation already exceeds sigma),
  witnesses  every refutation witness is re-evaluated at 80 digits and must exceed sigma,
  domain     D is never TRUE when a sampled point is undefined.

Plus a margin-coverage profile: how small a margin each method can certify within the box budget.

    python experiments/run_external.py ref | <method> [seconds]   methods: nt1 ntf ntm mpiv
"""
from __future__ import annotations

import json
import sys
import time
import warnings
from fractions import Fraction as Q
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "src"), str(HERE)]
warnings.filterwarnings("ignore")

import mpmath as mp  # noqa: E402
import numpy as np  # noqa: E402

import baselines  # noqa: E402
import fpbench  # noqa: E402
from fuzz import point_value  # noqa: E402
from numtrust import Claim, certify  # noqa: E402
from numtrust.certify import _nominal  # noqa: E402

mp.mp.dps = 80
RAW = ROOT / "results" / "raw"
MARGINS = [0.9, 1.01, 1.1, 1.5, 4.0]
BUDGET = 1000
METHODS = ("nt1", "ntf", "ntm", "mpiv")


def dev_reference(p, seed=0):
    """Return dict(dev_lb, undefined, n_points) from 80-digit evaluation at sampled points."""
    from scipy.optimize import differential_evolution
    from scipy.stats import qmc
    names = sorted(p.box)
    lo = np.array([float(p.box[v][0]) for v in names])
    hi = np.array([float(p.box[v][1]) for v in names])
    rng = np.random.default_rng(seed)
    pts = lo + qmc.Sobol(d=len(names), scramble=True, seed=seed).random(256) * (hi - lo)
    n_v = min(2 ** len(names), 128)
    bits = rng.integers(0, 2, size=(n_v, len(names)))
    pts = np.vstack([pts, np.where(bits == 1, hi, lo)])
    from floats import feval
    x0f = {v: np.float64(float(p.x0[v])) for v in names}
    f0f = float(feval(p.f, x0f, np.float64))

    def neg(X):
        vals = feval(p.f, {v: X[i] for i, v in enumerate(names)}, np.float64)
        d = np.abs(vals - f0f)
        return -np.where(np.isfinite(d), d, 0.0)

    try:
        res = differential_evolution(neg, list(zip(lo, hi)), seed=seed, maxiter=40, popsize=12, tol=0,
                                     polish=False, vectorized=True, updating="deferred")
        pts = np.vstack([pts, res.x[None, :]])
    except Exception:
        pass
    q = lambda x: mp.mpf(Q(float(x)).numerator) / Q(float(x)).denominator
    env0 = {v: mp.mpf(p.x0[v].numerator) / p.x0[v].denominator for v in names}
    f0 = point_value(p.f, env0)
    if f0 is None:
        return {"dev_lb": None, "undefined": True, "n_points": 0, "f0_undefined": True}
    best, undefined = mp.mpf(0), False
    for row in pts:
        env = {v: q(row[i]) for i, v in enumerate(names)}
        val = point_value(p.f, env)
        if val is None:
            undefined = True
            continue
        best = max(best, abs(val - f0))
    return {"dev_lb": mp.nstr(best, 40), "undefined": undefined, "n_points": int(len(pts))}


def witness_exceeds(p, w, sigma):
    names = sorted(p.box)
    env = {v: mp.mpf(Q(w[v]).numerator) / Q(w[v]).denominator for v in names}
    env0 = {v: mp.mpf(p.x0[v].numerator) / p.x0[v].denominator for v in names}
    a, b = point_value(p.f, env), point_value(p.f, env0)
    if a is None or b is None:
        return None
    return bool(abs(a - b) > mp.mpf(sigma.numerator) / sigma.denominator)


def run_ref(insts):
    path = RAW / "D_ref.json"
    out = json.loads(path.read_text()) if path.exists() else {}
    t0 = time.perf_counter()
    for i, (name, p) in enumerate(insts):
        if str(i) in out:
            continue
        out[str(i)] = {"name": name, "vars": len(p.box), **dev_reference(p)}
        if time.perf_counter() - t0 > 240:
            break
        if i % 10 == 0:
            path.write_text(json.dumps(out))
    path.write_text(json.dumps(out))
    print(f"ref: {len(out)}/{len(insts)}")


def claim_for(p, sigma):
    F0, _ = _nominal(p)
    y = (F0.lo + F0.hi) / 2 if F0 is not None else Q(0)
    return Claim.build(y, max(Q(1), abs(y)) * 10**6, sigma)


def run_method(insts, key, seconds=240):
    ref = json.loads((RAW / "D_ref.json").read_text())
    path = RAW / f"D_{key}.json"
    out = json.loads(path.read_text()) if path.exists() else {}
    t0 = time.perf_counter()
    for i, (name, p) in enumerate(insts):
        if str(i) in out or str(i) not in ref:
            continue
        r = ref[str(i)]
        row = {"name": name, "vars": len(p.box), "dev_lb": r["dev_lb"], "undefined": r["undefined"], "res": {}}
        if r["dev_lb"] is not None and float(r["dev_lb"]) > 0 and not r["undefined"]:
            dev = Q(mp.nstr(mp.mpf(r["dev_lb"]), 30))
            margins = MARGINS
        else:
            dev, margins = Q(1), [1.1]  # undefined or constant: only the domain axis is informative
        for m in margins:
            sigma = dev * Q(str(m))
            c = claim_for(p, sigma)
            t1 = time.perf_counter()
            if key == "mpiv":
                o = baselines.mpmath_interval(p, c, budget=BUDGET)
                cell = {"S": {"accept": "true", "reject": "false", "unknown": "unknown"}[o],
                        "D": "true" if o == "accept" else "unknown", "boxes": None, "witness_ok": None}
            else:
                rep = certify(p, c, budget=BUDGET, mean_value=key != "nt1", monotone=key == "ntm") \
                    if key != "nt1" else certify(p, c, budget=1, mean_value=False, monotone=False)
                w = witness_exceeds(p, rep.witnesses["S"], sigma) if "S" in rep.witnesses else None
                cell = {"S": rep.axes["S"].value, "D": rep.axes["D"].value, "boxes": rep.boxes_examined,
                        "witness_ok": w}
            cell["sec"] = time.perf_counter() - t1
            row["res"][str(m)] = cell
        out[str(i)] = row
        if time.perf_counter() - t0 > seconds:
            break
    path.write_text(json.dumps(out))
    print(f"{key}: {len(out)}/{len(insts)} instances ({time.perf_counter() - t0:.0f}s)")


if __name__ == "__main__":
    insts, _ = fpbench.load_external()
    RAW.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "ref":
        run_ref(insts)
    else:
        run_method(insts, sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 240)
