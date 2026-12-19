# API

## `Problem.build(f, box, x0)`
`f`: expression string. `box`: `{name: (lo, hi)}`. `x0`: `{name: value}` inside the box.

## `Claim.build(y, tau, sigma, invariants=())`
Each invariant is an expression in `y` that must be `>= 0`.

## `certify(problem, claim, budget=4000, mean_value=True) -> Report`
`Report.axes`, `.status`, `.witnesses`, `.leaves`, `.boxes_examined`.

## `check_certificate(problem, claim, leaves, mean_value=True) -> bool`
Replays a certificate without search. Use the same `mean_value` as at certification.

## Command line
`numtrust spec.json [--out report.json] [--budget N] [--check certificate.json]`

Exit codes: `0` certified/valid, `1` refuted/invalid, `2` unknown (argument errors also exit 2).

## Precision
`numtrust.interval.PRECISION` (default 120 bits) affects completeness, not soundness.
