# Comparison protocol

All methods map (problem, claim) to `accept`, `reject` or `unknown` and are scored against analytic ground truth ("trustworthy" means S, E, C and D all hold).

| Method | Family | Notes |
|---|---|---|
| Run and trust | heuristic | accepts any finite result |
| float32/64 agreement + recompute | heuristic | binary32 vs binary64, reported value vs recomputation, invariants |
| Dense grid | heuristic | 101 / 31 / 11 points per axis for 1 / 2 / 3 variables |
| Sobol sampling | heuristic | 1024 scrambled points + vertices |
| Global optimiser | heuristic | `scipy` differential evolution on the worst deviation |
| SymPy critical points | exact | one variable, 3 s timeout, abstains on failure |
| mpmath.iv bisection | interval | established library, outward rounding, 2000-box budget, no mean-value form |
| numtrust (one box / bisection / full) | interval | ablations of the certifier |

Benchmark D replaces ground truth by three checks (see the paper): S never true below the sampled deviation, witnesses re-evaluated at 80 digits, D never true at an undefined sample.

Not run: FPTaylor, Daisy, Gappa, Rosa, Real2Float, Herbie, Arb. Only source archives of FPTaylor and Daisy were available and the environment had neither OCaml, Scala nor network; they bound round-off over a range (axis E only). Their benchmark inputs are used in D. **Do not cite this comparison as covering the tools.**

Results: `results/results.json`, per-instance rows in `results/raw/`, figures in `docs/img/`. Regenerate with `make reproduce`.
