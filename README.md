<p align="center"><img src="assets/banner.png" alt="numtrust: Beyond Numerical Accuracy" width="100%"></p>

<p align="center"> <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&logo=python&logoColor=white" alt="Python"> <img src="https://img.shields.io/badge/License-MIT-16A34A?style=flat" alt="License"> <img src="https://img.shields.io/badge/Version-0.3.0-2563EB?style=flat" alt="Version"> <img src="https://img.shields.io/badge/Tests-17%20Passing-16A34A?style=flat" alt="Tests"> <img src="https://img.shields.io/badge/Research-PDF-B91C1C?style=flat&logo=latex&logoColor=white" alt="Paper"> <img src="https://img.shields.io/badge/mpmath-Independent%20Checker-6366F1?style=flat" alt="mpmath"> <img src="https://img.shields.io/badge/NumPy-Experiments-013243?style=flat&logo=numpy&logoColor=white" alt="NumPy"> <img src="https://img.shields.io/badge/SciPy-Experiments-8CAAE6?style=flat&logo=scipy&logoColor=white" alt="SciPy"> <img src="https://img.shields.io/badge/SymPy-Baseline-3B5526?style=flat&logo=sympy&logoColor=white" alt="SymPy"> <img src="https://img.shields.io/badge/Matplotlib-Figures-11557C?style=flat" alt="Matplotlib"> <img src="https://img.shields.io/badge/GitHub_Actions-CI-2088FF?style=flat&logo=githubactions&logoColor=white" alt="GitHub Actions"> </p> 

<p align="center">
<a href="paper/main.pdf"><b>Paper</b></a> &nbsp;·&nbsp;
<a href="#quick-start"><b>Quick start</b></a> &nbsp;·&nbsp;
<a href="#evidence"><b>Evidence</b></a> &nbsp;·&nbsp;
<a href="docs/REVIEW.md"><b>Self-review</b></a> &nbsp;·&nbsp;
<a href="docs/ARCHITECTURE.md"><b>Architecture</b></a> &nbsp;·&nbsp;
<a href="README.ar.md"><b>العربية</b></a>
</p>

## Overview

**numtrust** decides whether a computed value can be trusted and produces evidence that a third party can check. It is the reference implementation of the paper [*Beyond Numerical Accuracy*](paper/main.pdf) by Ayoub Issa.

A value can be accurate at one input and still be untrustworthy. numtrust separates four properties, proves or refutes each, and ships a **replayable certificate** that a second, independent interval kernel can re-check.

| Axis | Question | Verdict |
|---|---|---|
| **S** Stability | Does the output stay within σ for every admissible input in the box? | `true` / `false` / `unknown` |
| **E** Error | Is the reported value within τ of the exact value at x₀? | `true` / `false` / `unknown` |
| **C** Consistency | Does the reported value satisfy the declared invariants? | `true` / `false` / `unknown` |
| **D** Domain | Is every operation defined on the whole box? | `true` / `false` / `unknown` |

The overall result is `CERTIFIED` (all axes true, with a certificate), `REFUTED` (some axis false, with an exact witness) or `UNKNOWN` (budget exhausted: the tool abstains instead of guessing).

<p align="center"><img src="assets/pipeline.png" alt="numtrust pipeline" width="100%"></p>

## Quick start

```bash
pip install .                    # certifier: pure Python 3.10+, no dependencies
pip install ".[independent]"     # adds mpmath for the independent checker
```

```python
from numtrust import Problem, Claim, certify, check_certificate
from numtrust.independent import check_certificate_independent

problem = Problem.build("x*(1 - x)", box={"x": (0, 1)}, x0={"x": "0.5"})
claim = Claim.build(y="0.25", tau="1e-9", sigma="0.3", invariants=["y", "1 - y"])

report = certify(problem, claim)
print(report.status, {a: v.value for a, v in report.axes.items()})      # CERTIFIED, all true
assert check_certificate(problem, claim, report.leaves)                  # same kernel
assert check_certificate_independent(problem, claim, report.leaves)      # mpmath.iv kernel
```

```bash
numtrust examples/certified.json --out cert.json
numtrust examples/certified.json --check cert.json --independent
```

Exit codes: `0` certified or valid, `1` refuted or invalid, `2` unknown.

<p align="center"><img src="docs/img/fig8_anatomy.png" alt="A certificate and a refutation" width="92%"></p>

## Evidence

Four benchmarks, **1214 instances**: **A** designed families, 1 variable (n = 500); **B** random polynomials, undesigned (n = 300); **C** designed families, 2–3 variables (n = 300), all with analytic ground truth (269 of these 1100 are trustworthy); and **D**, **114 external expressions** taken unchanged from the FPBench corpora shipped with Daisy and from FPTaylor's own input files.

| Result | Value |
|---|---|
| False accepts, full certifier, A–C | **0 of 831** untrustworthy instances |
| Incorrect axis verdicts, A–C | **0** |
| Violations on external benchmark D | **0** |
| Refutation witnesses confirmed at 80 digits | **108 / 108** |
| Certificates re-checked by the independent kernel | **269 / 269** |
| Fuzzed expressions, values outside an enclosure | **0** of 23680 point values |

False accepts (FA) and abstentions (Ab) on benchmarks A–C; all bisection methods share a 2000-box budget:

| Method | A: FA | A: Ab | B: FA | B: Ab | C: FA | C: Ab |
|---|--:|--:|--:|--:|--:|--:|
| Run and trust (no checks) | 391 | 0 | 201 | 0 | 239 | 0 |
| float32/64 agreement + recompute | 176 | 0 | 61 | 0 | 109 | 0 |
| Dense grid | 40 | 0 | 0 | 0 | 18 | 0 |
| Sobol sampling (1k) | 26 | 0 | 0 | 0 | 18 | 0 |
| Global optimiser (DE) | 15 | 0 | 0 | 0 | 3 | 0 |
| SymPy critical points | 0 | 98 | — | — | — | — |
| mpmath.iv bisection | 0 | 23 | 0 | 0 | 0 | 15 |
| numtrust, one box | 0 | 73 | 0 | 65 | 0 | 39 |
| numtrust, bisection | 0 | 0 | 0 | 0 | 0 | 0 |
| numtrust, + mean-value | 0 | 0 | 0 | 0 | 0 | 0 |
| **numtrust, full (+ monotone)** | 0 | 0 | 0 | 0 | 0 | 0 |

<p align="center"><img src="docs/img/fig11_decision_plane.png" alt="Soundness, completeness and run time" width="100%"></p>

External benchmark D has no closed-form truth, so it is judged by three checks: S is never `true` where a sampled point already violates σ, every witness is re-evaluated at 80 digits, and D is never `true` at an undefined sample. Expressions (of 102 with a defined sample set) certified for S and D at σ = r · (sampled deviation):

| Method | r = 1.01 | r = 1.1 | r = 1.5 | r = 4 |
|---|--:|--:|--:|--:|
| numtrust, one box | 20 | 21 | 43 | 65 |
| mpmath.iv bisection | 72 | 83 | 92 | 99 |
| numtrust, + mean-value | 83 | 95 | 99 | 99 |
| **numtrust, full (+ monotone)** | 86 | 95 | 99 | 99 |

<p align="center"><img src="docs/img/fig13_external.png" alt="External benchmark" width="92%"></p>

**How to read this honestly**

- Heuristics fail where theory says: narrow peaks and cancellation. On undesigned random polynomials (B), sampling and optimisation made no false accept, so their failure rates on A and C do not describe practice.
- `mpmath.iv` is a strong sound baseline and faster in Python. Its lower coverage on D at small margins comes from lacking the mean-value form, not from the library.
- The monotonicity bound gives a modest gain (21074 → 19569 boxes on D) and is large only for functions with monotone regions.
- Cost is exponential in the number of variables; beyond a handful of variables numtrust abstains.
- **FPTaylor, Daisy, Gappa, Rosa, Real2Float, Herbie and Arb were not run.** Only source archives of FPTaylor and Daisy were available and the evaluation environment had no OCaml or Scala toolchain. Their benchmark inputs are used (`data/`, original MIT and Apache-2.0 licences). See [docs/COMPARISON.md](docs/COMPARISON.md).

<p align="center"><img src="docs/img/fig10_failmap.png" alt="False accepts per method and group" width="100%"></p>

## Reproduce

```bash
pip install ".[experiments]"
make test          # 17 unit tests
make reproduce     # all experiments, tables and figures (uses cached per-instance results)
make paper         # compile paper/main.pdf
```

Per-instance outcomes are cached in `results/raw/`; delete the folder to recompute (about ten minutes on one core).

## Repository

| Path | Content |
|---|---|
| `src/numtrust/` | certifier, exact rational interval kernel, expressions, witnesses, independent checker, CLI |
| `experiments/` | benchmarks A–D, all baselines, figures; `run_all.py` regenerates everything |
| `data/` | external benchmark inputs with their licences |
| `results/` | `results.json` and per-instance raw outcomes |
| `paper/` | LaTeX source, figures, compiled PDF |
| `docs/` | theory, architecture, comparison, adversarial self-review, reproducibility |
| `tests/` | 17 tests: arithmetic, certifier, independent checker, fuzzing, ground-truth validation |
| `assets/` | banner and pipeline diagram (`make_assets.py` redraws them) |

## Scope and limits

Closed-form expressions only (+, −, ×, ÷, integer powers); no loops, branches or transcendental functions. Exponential in dimension. Neither the kernel nor the checker is mechanised in a proof assistant. See the paper's limitations section and [docs/REVIEW.md](docs/REVIEW.md).

## Citation and licence

See [CITATION.cff](CITATION.cff). Released under the [MIT licence](LICENSE). An AI assistant (Claude, Anthropic) helped draft code and manuscript; the author is responsible for the content.lped draft code and manuscript; the author is responsible for the content.
