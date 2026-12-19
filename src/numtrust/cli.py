"""Command line: python -m numtrust.cli spec.json [--out certificate.json]"""
import argparse
import json
import sys

from . import __version__
from .certify import Claim, Problem, certify, check_certificate


def load(spec: dict):
    problem = Problem.build(spec["f"], spec["box"], spec["x0"])
    c = spec["claim"]
    return problem, Claim.build(c["y"], c["tau"], c["sigma"], c.get("invariants", []))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="numtrust")
    ap.add_argument("spec")
    ap.add_argument("--out", help="write the report and certificate as JSON")
    ap.add_argument("--budget", type=int, default=4000)
    ap.add_argument("--check", help="replay a certificate file against the spec")
    ap.add_argument(
        "--independent",
        action="store_true",
        help="with --check: replay with the independent mpmath kernel (needs numtrust[independent])",
    )
    ap.add_argument("--version", action="version", version=f"numtrust {__version__}")
    args = ap.parse_args(argv)
    with open(args.spec, encoding="utf-8") as fh:
        # keep decimal literals exact
        problem, claim = load(json.load(fh, parse_float=str))
    if args.check:
        with open(args.check, encoding="utf-8") as fh:
            cert = json.load(fh)
        leaves = cert["leaves"]
        # certificates from 0.2 have no options: mean-value form on, monotonicity bound off
        opts = cert.get("options", {"mean_value": True, "monotone": False})
        if args.independent:
            from .independent import check_certificate_independent
            ok = check_certificate_independent(problem, claim, leaves, **opts)
        else:
            ok = check_certificate(problem, claim, leaves, **opts)
        print("VALID" if ok else "INVALID")
        return 0 if ok else 1
    r = certify(problem, claim, args.budget)
    out = {"status": r.status, "axes": {k: v.value for k, v in r.axes.items()},
           "witnesses": r.witnesses, "boxes_examined": r.boxes_examined,
           "options": {"mean_value": True, "monotone": True}, "leaves": r.leaves}
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=2)
    print(json.dumps({k: v for k, v in out.items() if k != "leaves"}, indent=2))
    return {"CERTIFIED": 0, "REFUTED": 1, "UNKNOWN": 2}[r.status]


if __name__ == "__main__":
    sys.exit(main())
