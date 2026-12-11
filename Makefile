PYTHON ?= python3
VENV ?= .venv

.PHONY: install test
install:
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/python -m pip install -r requirements.txt -e .

test:
	$(VENV)/bin/python -m unittest discover -s tests -v
