PYTHON ?= python
.PHONY: all etl train charts dashboard test verify demo

all: etl train charts dashboard test verify
.NOTPARALLEL:

etl:
	$(PYTHON) -m src.etl
train:
	$(PYTHON) -m src.train
charts:
	$(PYTHON) -m src.charts
dashboard:
	$(PYTHON) tools/dashboard.py
test:
	$(PYTHON) -m pytest -q
verify:
	$(PYTHON) -m src.verify
demo:
	$(PYTHON) -m src.predict 2024-12-31 --history artifacts/example_history.csv
