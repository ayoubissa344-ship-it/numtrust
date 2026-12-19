# Reproducibility

```bash
pip install -e ".[experiments]"
make test        # unit tests
make reproduce   # results/results.json, table and figures (under 2 minutes on the reference machine)
make paper       # paper/main.pdf (needs TeX Live and latexmk)
```

Reference run: Python 3.12.3, NumPy 2.5.4. Seed: 2026. Verdict counts are deterministic; run times are not.
The prose of the paper quotes values from `results/results.json`; if you change the experiments, update the text.

## v0.2.0 notes

Benchmark outcomes are cached per instance in `results/raw/`; `make reproduce` reuses them. Delete the folder (or pass `--force`) to recompute; the first full run takes roughly ten minutes on one core. Install `.[experiments]` first. Timings are machine-dependent.
