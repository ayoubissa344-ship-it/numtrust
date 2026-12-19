# Adversarial self-review

Written as a hostile referee would write it. Status is as of v0.2.0. Severity: **S1** invalidates a claim, **S2** weakens it, **S3** presentational.

| # | Finding | Sev. | Status |
|---|---|:--:|---|
| 1 | **The baselines were straw men.** The sampling, Sobol and optimiser baselines did not compare the reported value with a recomputation, so every perturbed value passed. This inflated their false accepts (for example 81 → 40 on A for the dense grid). | S1 | **Fixed.** All heuristics now include the check; the paper says so. |
| 2 | **Circular benchmark.** Families A and C are the failure modes the heuristics are known to have. Their failure rates prove nothing about practice. | S2 | **Mitigated.** Benchmark B (random polynomials, fixed σ factors, 50-digit critical points) was added. On B, grid, Sobol and DE make **zero** false accepts. The paper reports this against the story. |
| 3 | **No comparison with established tools.** FPTaylor, Daisy, Gappa, Arb were not run. | S2 | **Partly open.** Only source archives of FPTaylor and Daisy were available, and the environment had no OCaml, Scala or network. Their *benchmark inputs* now form external benchmark D (114 expressions); the tools themselves remain unrun. Compared with SymPy, `mpmath.iv`, sampling, optimisation. |
| 4 | **`mpmath.iv` bisection is as sound and faster** on A–C. The certifier's advantage is not speed. | S2 | **Accepted, stated.** Value claimed: four-axis verdict, partial domains (`mpmath.iv` abstains on 23 of A and 15 of C), witnesses, certificates. |
| 5 | **Checker independence was overstated.** Same kernel replayed the certificate. | S1 | **Fixed in part.** `numtrust.independent` re-evaluates with `mpmath.iv`; shares the expression tree and the certificate format (bisection rule, acceptance test). A bug in the parser or in the rule is not caught. |
| 6 | **Exponential in dimension.** | S2 | **Quantified, partly mitigated.** Natural extension fails the 30 000-box budget at n=5; mean-value reaches n=6 (13 567 boxes); the new monotonicity bound needs 2^(n+1)−1 boxes on that separable test. The test is favourable; the growth stays exponential. |
| 7 | **Ground truth could be wrong.** | S1 | **Tested.** `tests/test_independent.py::GroundTruth` checks that analytic deviations dominate sampled ones for benchmark C. Monotonicity arguments (vertex extrema) are documented in `benchmark_nd.py`. Still a derivation by the author. |
| 8 | **Single seed per benchmark**, no variance across seeds. | S3 | Open. |
| 9 | **Soundness is empirical plus a short proof.** No mechanised proof; Python `Fraction` and `isqrt` are trusted. | S2 | Open. Fuzzing: 4000 expressions, 0 violations, 1632 skipped as undefined. |
| 10 | **Tolerance semantics.** E and C are decided against a point value derived from the same expression; a wrong *expression* is out of scope. | S2 | Stated in the paper; unchanged. |
| 11 | **Novelty is organisational**: tools are classical. | S3 | Stated in the abstract and introduction. |
| 12 | **Run time** is Python-bound; timings compare implementations, not algorithms. | S3 | Stated; times in `results.json` are machine-dependent. |

What would change my mind about the headline claim: a counterexample where the certifier says `CERTIFIED` and the instance is untrustworthy, or a certificate that the independent checker rejects while the native one accepts. Neither occurred in 1100 instances and 4000 fuzzed expressions; the right response to that is to look harder, not to relax.

## Added in 0.3

| # | Finding | Sev. | Status |
|---|---|:--:|---|
| 13 | **All benchmarks A–C were author-made.** | S1 | **Mitigated.** D: 114 expressions from FPBench and FPTaylor, unedited. No author-derived truth, so D shows unsoundness (none found) rather than tightness. |
| 14 | **D references are sampled lower bounds.** A poor sample makes a margin look larger than it is. | S2 | Open. Soundness checks use r = 0.9 and exact 80-digit witness re-evaluation, which are robust to this. Margin coverage is relative to the sample. |
| 15 | **Monotonicity bound adds new soundness-critical code.** | S1 | Proved (Proposition in paper), mirrored in the independent kernel, fuzzed (7000 expressions, 0 violations). Its measured benefit on A–D is small. |
| 16 | **Parser coverage on external corpora is partial** (59 of 130 FPBench cores, 55 FPTaylor expressions). | S3 | Reported with reasons; unsupported entries are counted, not dropped silently. |
| 17 | **The gain over `mpmath.iv` on D comes from the mean-value form**, not from the method as a whole. | S3 | Stated in the paper. |
