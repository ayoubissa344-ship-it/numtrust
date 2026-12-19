"""Regenerate every number, table and figure of the paper:   python experiments/run_all.py

Benchmark outcomes are cached in results/raw (see run_bench.py); delete that folder or pass
--force to recompute them. Everything else is recomputed on each run.
"""
from __future__ import annotations

import json
import platform
import sys
import time
import warnings
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "src"), str(HERE)]
warnings.filterwarnings("ignore")

import numpy as np  # noqa: E402

import baselines  # noqa: E402
import figures as F  # noqa: E402
import fuzz  # noqa: E402
import run_bench  # noqa: E402
from common import style, wilson  # noqa: E402
from floats import feval  # noqa: E402
from numtrust import Claim, Interval, Problem, certify, check_certificate, interval, parse  # noqa: E402
from numtrust.certify import _split  # noqa: E402
from numtrust.expr import enclose  # noqa: E402
from numtrust.witnesses import all_witnesses  # noqa: E402

TITLES = {"A": "A  designed families, 1 variable", "B": "B  random polynomials, 1 variable",
          "C": "C  designed families, 2\u20133 variables"}


# ------------------------------------------------------------------ small experiments

def exp_independence():
    rows, pats, ok = [], [], 0
    for bits, (p, c) in all_witnesses():
        r = certify(p, c)
        got = [r.axes[a].value == "true" for a in "SECD"]
        ok += got == list(bits) and "unknown" not in [v.value for v in r.axes.values()]
        rows.append(got); pats.append(bits)
    F.fig_independence(rows, pats)
    return {"matched": ok, "total": 16}


def exp_precision():
    exact = Q(-54767, 66192)
    precs, errs, vals = list(range(6, 46)), [], []
    for p in precs:
        with localcontext() as ctx:
            ctx.prec = p
            a, b = Decimal(77617), Decimal(33096)
            v = (Decimal("333.75") * b**6 + a**2 * (11 * a**2 * b**2 - b**6 - 121 * b**4 - 2)
                 + Decimal("5.5") * b**8 + a / (2 * b))
        vals.append(float(v))
        errs.append(float(max(abs(Q(Decimal(repr(float(v)))) - exact), Q(1, 10**18))))
    bad = [e > 1e-3 for e in errs]
    rump = parse("333.75*b**6 + a**2*(11*a**2*b**2 - b**6 - 121*b**4 - 2) + 5.5*b**8 + a/(2*b)")
    point = {"a": Interval.make(77617), "b": Interval.make(33096)}
    sweep, default = [], interval.PRECISION
    try:
        for bits in range(60, 261, 20):
            interval.PRECISION = bits
            R = enclose(rump, point)
            sweep.append({"bits": bits, "width": float(R.width), "contains": bool(R.lo <= exact <= R.hi)})
    finally:
        interval.PRECISION = default
    F.fig_precision(errs, precs, sweep)
    absorb = {"float32": float((np.float32(2**53) + np.float32(1)) - np.float32(2**53)),
              "float64": float((np.float64(2**53) + np.float64(1)) - np.float64(2**53))}
    return {"first_correct_digits": next(p for p, b in zip(precs, bad) if not b), "absorption": absorb,
            "enclosure_sweep": sweep, "always_contains": all(s["contains"] for s in sweep),
            "width_120": next(s["width"] for s in sweep if s["bits"] == 120),
            "width_200": next(s["width"] for s in sweep if s["bits"] == 200)}


def exp_width():
    f = parse("x*x*x - 2*x*x + x")  # exact range on [0,1] is [0, 4/27]
    ns, res = [2**k for k in range(0, 9)], {}
    for label, mv in (("natural", False), ("mean-value", True)):
        res[label] = []
        for n in ns:
            R = [enclose(f, {"x": Interval(Q(i, n), Q(i + 1, n))}, mv) for i in range(n)]
            res[label].append(float(max(r.hi for r in R) - min(r.lo for r in R) - Q(4, 27)))
    orders = {k: float(-np.polyfit(np.log(ns[4:]), np.log(v[4:]), 1)[0]) for k, v in res.items()}
    F.fig_width(ns, res, orders)
    return {"order": orders}


def exp_adversary():
    qs = [Q(i, 6) for i in range(7)]
    prod = "*".join(f"(x - {i}/6)**2" for i in range(7))
    h = parse(f"x + {10**8}*{prod}")
    xs = np.linspace(0, 1, 2000)
    hv = feval(h, {"x": xs}, np.float64)
    F.fig_adversary(xs, hv, [float(v) for v in qs], float(np.max(hv)))
    r = certify(Problem.build(h, {"x": (0, 1)}, {"x": 0}), Claim.build(0, 0, 1))
    from numtrust.expr import evaluate
    pass_at_q = all(evaluate(h, {"x": Interval.make(v)}).hi <= 1 + Q(1, 10**20) for v in qs)
    return {"sup_seen": float(np.max(hv)), "queried_points_pass": pass_at_q, "certifier_S": r.axes["S"].value}


def exp_cost():
    deltas = [10.0**-k for k in range(1, 7)]
    res = {}
    for label, mv in (("natural", False), ("mean-value", True)):
        res[label] = []
        for d in deltas:
            p = Problem.build("x*(1-x)", {"x": (0, 1)}, {"x": 0})
            r = certify(p, Claim.build(0, 0, Q(1, 4) * (1 + Q(str(d)))), budget=200000, mean_value=mv)
            res[label].append(r.boxes_examined if r.status == "CERTIFIED" else None)
    F.fig_cost(deltas, res)
    return {"deltas": deltas, "boxes": res}


def exp_scaling(budget=30000, delta=Q(1, 10)):
    dims = list(range(1, 7))
    spec = (("nat", "natural extension", F.C["amber"], "o", False, False),
            ("mv", "+ mean-value", F.C["blue"], "s", True, False),
            ("mono", "+ monotone", F.C["violet"], "^", True, True))
    out = {}
    for key, _, _, _, mv, mono in spec:
        out[key] = []
        for n in dims:
            names = [f"x{i}" for i in range(n)]
            f = " + ".join(f"{v}*(1 - {v})" for v in names)
            p = Problem.build(f, {v: (0, 1) for v in names}, {v: Q(0) for v in names})
            t0 = time.perf_counter()
            r = certify(p, Claim.build(0, 0, Q(n, 4) * (1 + delta)), budget=budget, mean_value=mv, monotone=mono)
            out[key].append({"n": n, "status": r.status, "boxes": r.boxes_examined,
                             "seconds": time.perf_counter() - t0})
            if out[key][-1]["seconds"] > 60:
                break
    m = min(len(v) for v in out.values())
    F.fig_scaling(dims[:m], [(lab, col, mk, out[k][:m]) for k, lab, col, mk, _, _ in spec], budget)
    return {"budget": budget, "delta": float(delta), **{k: v[:m] for k, v in out.items()}}


def exp_external():
    """Benchmark D summary from the cached per-instance files (see run_external.py)."""
    import fpbench
    raw = ROOT / "results" / "raw"
    margins = [1.01, 1.1, 1.5, 4.0]
    data = {k: json.loads((raw / f"D_{k}.json").read_text()) for k in ("nt1", "ntf", "ntm", "mpiv")}
    ref = json.loads((raw / "D_ref.json").read_text())
    _, rep = fpbench.load_external()
    defined = [i for i, r in ref.items() if not r["undefined"] and r["dev_lb"] is not None]
    cov, checks = {}, {}
    for k, d in data.items():
        cov[k] = [sum(d[i]["res"][str(m)]["S"] == "true" and d[i]["res"][str(m)]["D"] == "true" for i in defined)
                  for m in margins]
        wit = [c["witness_ok"] for row in d.values() for c in row["res"].values() if c["witness_ok"] is not None]
        checks[k] = {
            "S_true_below_sampled_deviation": sum(d[i]["res"]["0.9"]["S"] == "true" for i in defined),
            "D_true_with_undefined_sample": sum(any(c["D"] == "true" for c in row["res"].values())
                                                for i, row in d.items() if ref[i]["undefined"]),
            "witnesses": len(wit), "witnesses_confirmed_at_80_digits": sum(bool(w) for w in wit),
            "median_seconds": float(np.median([c["sec"] for row in d.values() for c in row["res"].values()]))}
    pairs = [(data["ntf"][i]["res"]["1.01"]["boxes"], data["ntm"][i]["res"]["1.01"]["boxes"]) for i in defined]
    F.fig_external(cov, margins, pairs, len(defined))
    return {"instances": len(ref), "defined": len(defined), "undefined_samples": len(ref) - len(defined),
            "sources": rep, "margins": margins, "coverage": cov, "checks": checks, "budget": 1000,
            "boxes_total": {"ntf": sum(p[0] for p in pairs), "ntm": sum(p[1] for p in pairs)},
            "variables": {"max": max(r["vars"] for r in ref.values()),
                          "median": float(np.median([r["vars"] for r in ref.values()]))}}


# ------------------------------------------------------------------ certificate pictures

def _boxes(problem, leaves, names):
    out, depths = [], []
    for path in leaves:
        box = {k: Interval(*v) for k, v in problem.box.items()}
        for bit in path:
            box = _split(box, problem.box)[int(bit)]
        out.append(box); depths.append(len(path))
    return out, depths


def exp_anatomy():
    expr = "(x**3 - 3*x + 1)/(x**2 + 2)"
    lo, hi, x0 = -2, 2, Q(1, 2)
    f = parse(expr)
    xs = np.linspace(lo, hi, 800)
    curve = feval(f, {"x": xs}, np.float64)
    f0 = float(feval(f, {"x": np.float64(.5)}, np.float64))
    dev = float(np.max(np.abs(feval(f, {"x": np.linspace(lo, hi, 400001)}, np.float64) - f0)))
    out = {}
    for tag, factor in (("cert", Q(105, 100)), ("ref", Q(95, 100))):
        sigma = Q(round(dev * float(factor) * 1e9), 10**9)
        p = Problem.build(expr, {"x": (lo, hi)}, {"x": x0})
        c = Claim.build(Q(float(f0)).limit_denominator(10**12), "1e-6", sigma)
        r = certify(p, c, budget=4000)
        boxes, depths = ([], [])
        if r.status == "CERTIFIED":
            bx, depths = _boxes(p, r.leaves, "x")
            boxes = [(float(b["x"].lo), float(b["x"].hi), *(float(t) for t in (enclose(f, b).lo, enclose(f, b).hi)))
                     for b in bx]
        wit = None
        if "S" in r.witnesses:
            wx = Q(r.witnesses["S"]["x"])
            wit = (float(wx), float(feval(f, {"x": np.float64(float(wx))}, np.float64)))
        out[tag] = {"lo": lo, "hi": hi, "x0": .5, "f0": f0, "sigma": float(sigma), "sigma_label": f"{float(sigma):.3f}",
                    "curve": curve, "boxes": boxes, "depths": depths, "examined": r.boxes_examined,
                    "witness": wit, "status": r.status}
    F.fig_anatomy(out["cert"], out["ref"])
    return {t: {"status": d["status"], "leaves": len(d["boxes"]), "boxes_examined": d["examined"]} for t, d in out.items()}


def exp_tiling():
    expr = "1/(1 + 8*(x*x + y*y - 3/5*x + 2/5*y + 13/100))"  # equals 1/(1+8((x-.3)^2+(y+.2)^2))
    f = parse(expr)
    g = np.linspace(-1, 1, 301)
    X, Y = np.meshgrid(g, g)
    Z = feval(f, {"x": X, "y": Y}, np.float64)
    dev = float(np.max(np.abs(Z - 1)))
    far = (-1.0, 1.0)
    out = {}
    for tag, factor in (("cert", Q(1002, 1000)), ("ref", Q(998, 1000))):
        sigma = Q(round(dev * float(factor) * 1e9), 10**9)
        p = Problem.build(expr, {"x": (-1, 1), "y": (-1, 1)}, {"x": Q(3, 10), "y": Q(-1, 5)})
        r = certify(p, Claim.build(1, "1e-9", sigma), budget=6000)
        boxes, depths = [], []
        if r.status == "CERTIFIED":
            bx, depths = _boxes(p, r.leaves, "xy")
            boxes = [(float(b["x"].lo), float(b["x"].hi), float(b["y"].lo), float(b["y"].hi)) for b in bx]
        wit = None
        if "S" in r.witnesses:
            w = r.witnesses["S"]
            wit = (float(Q(w["x"])), float(Q(w["y"])))
        out[tag] = {"grid": (X, Y, Z), "boxes": boxes, "depths": depths, "examined": r.boxes_examined,
                    "witness": wit, "x0": (.3, -.2), "peak": far, "sigma_label": f"{float(sigma):.4f}",
                    "status": r.status}
    hist = np.unique(out["cert"]["depths"], return_counts=True) if out["cert"]["depths"] else ([], [])
    F.fig_tiling(out["cert"], out["ref"], hist)
    return {t: {"status": d["status"], "leaves": len(d["boxes"]), "boxes_examined": d["examined"]} for t, d in out.items()}


# ------------------------------------------------------------------ benchmark analysis

def load_raw(force=False):
    raw = {}
    for b in run_bench.BENCHES:
        data = run_bench.load(b)
        raw[b] = {}
        for key, *_ in baselines.METHODS:
            if key in run_bench.SKIP.get(b, ()):
                continue
            raw[b][key] = run_bench.run_method(b, key, data, force)
    return raw


def summarise(rows):
    t = F._counts(rows)
    good, bad = sum(r["good"] for r in rows), sum(not r["good"] for r in rows)
    t.update(n=len(rows), n_trustworthy=good, n_untrustworthy=bad, seconds=round(sum(r["sec"] for r in rows), 2),
             false_accept_rate=t["false_accept"] / bad, false_accept_ci=[round(x, 4) for x in wilson(t["false_accept"], bad)],
             correct_accept_rate=t["true_accept"] / good,
             correct_accept_ci=[round(x, 4) for x in wilson(t["true_accept"], good)])
    return t


def analyse(raw):
    out = {b: {k: summarise(rows) for k, rows in methods.items()} for b, methods in raw.items()}
    certs = {}
    for b in raw:
        rows = raw[b]["ntf"]
        acc = [r for r in rows if r["out"] == "accept"]
        wrong = sum((v == "true" and not r["gt"][a]) or (v == "false" and r["gt"][a])
                    for r in rows if "axes" in r for a, v in r["axes"].items())
        certs[b] = {"certificates": len(acc), "replayed_native": sum(r["replay_native"] for r in acc),
                    "replayed_independent": sum(r["replay_independent"] for r in acc),
                    "wrong_axis_verdicts": wrong, "median_leaves": float(np.median([r["leaves"] for r in acc])),
                    "max_leaves": max(r["leaves"] for r in acc)}
    seconds = {k: sum(sum(r["sec"] for r in raw[b][k]) for b in raw if k in raw[b]) for k in F.ORDER}
    return out, certs, seconds


def write_table(stats):
    heads = {"A": f"A: designed, 1 var. ({stats['A']['trust']['n']} inst., {stats['A']['trust']['n_trustworthy']} trustworthy)",
             "B": f"B: random polynomials ({stats['B']['trust']['n']}, {stats['B']['trust']['n_trustworthy']})",
             "C": f"C: 2--3 variables ({stats['C']['trust']['n']}, {stats['C']['trust']['n_trustworthy']})"}
    lines = [r"\begin{tabular}{@{}lrrrrrrrrr@{}}\toprule",
             " & " + " & ".join(rf"\multicolumn{{3}}{{c}}{{{heads[b]}}}" for b in "ABC") + r" \\",
             r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}\cmidrule(lr){8-10}",
             "Method & " + " & ".join(["CA & FA & Ab"] * 3) + r" \\"]
    prev = None
    for k in F.ORDER:
        if prev is not None and F.KIND[k] != prev:
            lines.append(r"\midrule")
        prev = F.KIND[k]
        cells = []
        for b in "ABC":
            s = stats[b].get(k)
            cells += [str(s["true_accept"]), (rf"\textbf{{{s['false_accept']}}}" if s["false_accept"] else "0"),
                      str(s["unknown"])] if s else ["--"] * 3
        lines.append(f"{F.LABELS[k].replace('/', '/')} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    (ROOT / "paper" / "table_bench.tex").write_text("\n".join(lines) + "\n")


def exp_benchmarks(force=False):
    raw = load_raw(force)
    stats, certs, seconds = analyse(raw)
    F.fig_benchmark(raw, TITLES)
    groups = [("A", lambda f, fam=fam: f == fam, fam) for fam in ("quadratic", "spike", "pole", "sqrt", "cancel")]
    groups += [("B", lambda f, m=m: f == f"margin {m}x", f"random poly, \u03c3 = {m}\u00d7") for m in ("0.5", "0.9", "0.99", "1.01", "1.1", "2")]
    groups += [("C", lambda f, fam=fam: f.startswith(fam + "-"), f"{fam} (2D+3D)") for fam in
               ("multilinear", "spike", "cancel", "pole", "sqrt")]
    F.fig_failmap(raw, groups)
    F.fig_decision_plane(raw, seconds)
    write_table(stats)
    return stats, certs


def main(argv):
    force = "--force" in argv
    style()
    res = {"environment": {"python": platform.python_version(), "numpy": np.__version__}}
    steps = [("independence", exp_independence), ("precision", exp_precision), ("width", exp_width),
             ("adversary", exp_adversary), ("cost", exp_cost), ("scaling", exp_scaling),
             ("external", exp_external), ("anatomy", exp_anatomy), ("tiling", exp_tiling), ("fuzz", lambda: fuzz.run(trials=4000, points=10))]
    only = [a for a in argv if not a.startswith("--")]
    for name, fn in steps:
        if only and name not in only:
            continue
        t0 = time.perf_counter()
        res[name] = fn()
        print(f"{name:13s} {time.perf_counter() - t0:6.1f}s", flush=True)
    t0 = time.perf_counter()
    res["benchmarks"], res["certificates"] = exp_benchmarks(force)
    print(f"{'benchmarks':13s} {time.perf_counter() - t0:6.1f}s")
    (ROOT / "results" / "results.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("wrote results/results.json")


if __name__ == "__main__":
    main(sys.argv[1:])
