.PHONY: test reproduce paper lint clean
test:
	PYTHONPATH=src python3 -m unittest discover -s tests
reproduce:
	PYTHONPATH=src:experiments python3 experiments/run_all.py
paper:
	cd paper && latexmk -pdf -interaction=nonstopmode main.tex
lint:
	ruff check src
clean:
	cd paper && latexmk -c
