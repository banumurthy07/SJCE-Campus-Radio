# campusradio - common tasks. Requires Python >= 3.11, Liquidsoap >= 2.2, FFmpeg.
VENV ?= .venv
PY   := $(VENV)/bin/python

.PHONY: install test selftest demo clean

$(VENV):
	python3 -m venv $(VENV)

install: $(VENV)      ## create .venv and install campusradio (editable) + pytest
	$(PY) -m pip install -q --upgrade pip
	$(PY) -m pip install -q -e ".[test]"
	@echo "activate with: source $(VENV)/bin/activate"

test: install         ## unit tests + 40 s live station test (skipped without liquidsoap)
	$(PY) -m pytest -q tests

selftest: install     ## CLI walkthrough of a demo station -> PASS
	PATH=$(CURDIR)/$(VENV)/bin:$$PATH scripts/selftest.sh

demo: install         ## create ./demo-station with generated music
	$(VENV)/bin/campusradio init demo-station --demo

clean:
	rm -rf $(VENV) *.egg-info .pytest_cache demo-station
