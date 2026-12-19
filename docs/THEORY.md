# Theory summary

Full statements and proofs are in [`paper/main.pdf`](../paper/main.pdf).

| Result | Statement | Code |
|---|---|---|
| Independence | All 16 truth patterns of (S,E,C,D) occur | `witnesses.py`, `test_sixteen_witnesses` |
| Transfer | D, E, S give \|f(x) − y\| ≤ τ + σ on the box; sharp | proof only |
| Finite evidence | A sound stability certifier with only point/derivative queries on polynomials never accepts | `run_all.py:exp_adversary` (one instance) |
| Precision agreement | (2^p+1) − 2^p is 0 at every precision ≤ p | `run_all.py:exp_precision` (p = 53) |
| Soundness | `true` and `false` are proofs | `certify.py` |
| Conditional completeness | Positive margins and enough precision and budget give CERTIFIED | proof only |

Experiments illustrate the theorems; they do not prove them.
