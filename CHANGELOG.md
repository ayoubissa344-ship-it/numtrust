# Changelog

## 0.3.0
- Monotonicity-based enclosure (`monotone=True`, default), proved, mirrored in the independent checker, fuzzed.
- External benchmark D: 114 expressions from FPBench (Daisy corpora) and FPTaylor input files, with 80-digit witness verification.
- Certificates record enclosure options; paper rewritten for arXiv (related work, contributions, evaluation, limitations).
- Scaling experiment with three enclosure variants.


## 0.2.0
- Independent certificate checker on `mpmath.iv`; `--independent` CLI flag, `--version`.
- Benchmarks B (random polynomials) and C (2–3 variables); 1100 instances.
- Baselines: Sobol, differential evolution, SymPy, `mpmath.iv`; heuristics now compare the reported value with a recomputation.
- Differential fuzzing, ground-truth validation tests, dimension-scaling experiment.
- New figures (certificate anatomy, 2D tiling, failure map, decision summary, scaling).
- Paper rewritten around the new evidence; README rewritten; adversarial review added.


## 0.1.0 (2026-12-17)
- First release: four-axis certifier, certificates, benchmark, paper.
