.PHONY: test lint types unit fleet sim calibrate compare messy release noise chart reproduce agent real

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

# The comparison again, with uneven machines and outliers. Takes about 25 minutes.
messy:
	uv run python -m lemon.eval.messy

# How many healthy machines a software release gets flagged, with the old and new baselines.
release:
	uv run python -m lemon.eval.release

# How noisy the second container run was, from its job records.
noise:
	uv run python -m real.noise

chart:
	uv run python -m lemon.eval.chart

# Every simulated number and the main chart, from scratch. Takes about 25 minutes.
reproduce:
	$(MAKE) calibrate
	$(MAKE) compare
	$(MAKE) chart

# Builds the C++ agent and worker in a container, and runs their tests there.
agent:
	docker build -t pacer-machine -f real/Dockerfile .

# Needs Docker. Pass options with ARGS, for example: make real ARGS="--repeats 2"
real: agent
	docker compose -f real/compose.yaml up -d --wait
	uv run python -m real.run $(ARGS); status=$$?; \
	docker compose -f real/compose.yaml down -v; exit $$status
