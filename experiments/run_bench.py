"""Run every method on one benchmark and cache per-instance outcomes.

    python experiments/run_bench.py A            # all methods
    python experiments/run_bench.py C ntf mpiv   # selected methods

Raw per-instance outcomes go to results/raw/<bench>_<method>.json, so a long run can be split across
calls and every table and figure can be rebuilt without recomputation (``--force`` recomputes).
"""
from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT / "src"), str(HERE)]
warnings.filterwarnings("ignore")

import baselines  # noqa: E402
import benchmark  # noqa: E402
import benchmark_nd  # noqa: E402
import benchmark_poly  # noqa: E402
from numtrust import certify, check_certificate  # noqa: E402
from numtrust.independent import check_certificate_independent  # noqa: E402

RAW = ROOT / "results" / "raw"
BENCHES = {
    "A": ("designed, 1 variable", lambda: benchmark.build()),
    "B": ("random polynomials, 1 variable", lambda: benchmark_poly.build()),
    "C": ("designed, 2 and 3 variables", lambda: benchmark_nd.build()),
}
# SymPy is only applied to one-variable problems; on B it is the ground-truth oracle's cousin, so skipped.
SKIP = {"B": {"cas"}, "C": {"cas"}}


def load(bench):
    return BENCHES[bench][1]()


def run_method(bench, key, data, force=False):
    path = RAW / f"{bench}_{key}.json"
    if path.exists() and not force:
        return json.loads(path.read_text())
    fn = {m[0]: m[4] for m in baselines.METHODS}[key]
    rows = []
    for fam, p, c, gt in data:
        t0 = time.perf_counter()
        extra = {}
        try:
            if key in ("ntf", "ntm"):
                mono = key == "ntm"
                r = certify(p, c, budget=baselines.BUDGET, monotone=mono)
                out = {"CERTIFIED": "accept", "REFUTED": "reject", "UNKNOWN": "unknown"}[r.status]
                extra = {"boxes": r.boxes_examined, "axes": {a: v.value for a, v in r.axes.items()}}
                if out == "accept":
                    extra["leaves"] = len(r.leaves)
                    extra["replay_native"] = bool(check_certificate(p, c, r.leaves, monotone=mono))
                    extra["replay_independent"] = bool(check_certificate_independent(p, c, r.leaves, monotone=mono))
            else:
                out = fn(p, c)
        except Exception as exc:  # a crash is reported as an abstention and counted
            out, extra = "unknown", {"error": type(exc).__name__}
        rows.append({"family": fam, "out": out, "good": all(gt.values()), "gt": gt,
                     "sec": time.perf_counter() - t0, **extra})
    RAW.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows))
    return rows


def main(argv):
    force = "--force" in argv
    argv = [a for a in argv if a != "--force"]
    bench = argv[0]
    wanted = argv[1:] or [m[0] for m in baselines.METHODS]
    data = load(bench)
    for key in wanted:
        if key in SKIP.get(bench, ()):
            continue
        t0 = time.perf_counter()
        rows = run_method(bench, key, data, force)
        acc = sum(r["out"] == "accept" for r in rows)
        fa = sum(r["out"] == "accept" and not r["good"] for r in rows)
        print(f"{bench} {key:6s} n={len(rows)} accept={acc} false_accept={fa} "
              f"({time.perf_counter() - t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
