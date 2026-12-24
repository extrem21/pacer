.PHONY: test lint types unit sim

# The three checks are independent: `make -j3 test` runs them side by side.
test: lint types unit

lint:
	uv run ruff check .
	uv run ruff format --check .

types:
	uv run pyright

unit:
	uv run pytest -q

# Pass options with ARGS, for example: make sim ARGS="--seed 2 --slowdown 0.1"
sim:
	uv run python -m lemon.eval.simulate $(ARGS)
