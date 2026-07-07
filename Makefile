PYTHON ?= python3

.PHONY: test validate index check qa

test:
	$(PYTHON) -m unittest discover -s tests -v

validate:
	$(PYTHON) tools/ooc.py validate library --strict

index:
	$(PYTHON) tools/ooc.py index library

check:
	$(PYTHON) -m unittest discover -s tests -v
	$(PYTHON) tools/ooc.py validate library --strict
	$(PYTHON) tools/ooc.py index library --check

qa:
	$(PYTHON) tools/ooc.py qa library
