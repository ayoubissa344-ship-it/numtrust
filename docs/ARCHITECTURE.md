# Architecture

```mermaid
flowchart LR
  S[spec: f, box, x0, claim] --> P[expr.py: parse to tree]
  P --> C[certify.py: bisection of S and D, checks of E and C]
  K[interval.py: rational intervals, outward rounding] --> C
  C -->|CERTIFIED| L[certificate: bisection paths]
  C -->|REFUTED| W[exact witness]
  C -->|UNKNOWN| A[abstain]
  L --> N[native replay]
  L --> I[independent.py: mpmath.iv replay]
```

* **Kernel** (`interval.py`): exact rational endpoints, outward rounding to about 120 bits, integer square roots.
* **Enclosure** (`expr.py`): natural extension ∩ mean-value form; partial boxes for square roots.
* **Certifier** (`certify.py`): FIFO bisection of the relatively widest side; certificate = leaf paths (prefix-free, Σ2^-|p| = 1).
* **Independent checker** (`independent.py`): different arithmetic kernel; shares only the tree and the certificate format.
* **Experiments** (`experiments/`): benchmarks, baselines (`baselines.py`), caching runner (`run_bench.py`), orchestration (`run_all.py`), figures (`figures.py`).
