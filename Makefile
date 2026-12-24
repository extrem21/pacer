.PHONY: test lint types unit fleet sim calibrate compare

# These checks are independent: `make -j4 test` runs them side by side.
test: lint types unit fleet

lint:
	uv run ruff check .
	uv run ruff format --check .

types:
	uv run pyright

unit:
	uv run pytest -q --ignore=tests/test_fleet_wide.py

# Slower: simulates whole fleets.
fleet:
	uv run pytest -q tests/test_fleet_wide.py

# Pass options with ARGS, for example: make sim ARGS="--seed 2 --slowdown 0.1"
sim:
	uv run python -m lemon.eval.simulate $(ARGS)

# Sets thresholds on calibration seeds. Run before compare.
calibrate:
	uv run python -m lemon.eval.calibrate

compare:
	uv run python -m lemon.eval.compare
