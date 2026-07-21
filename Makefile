.PHONY: install test lint demo

install:
	python -m pip install -e ".[dev]"

test:
	pytest -q

lint:
	ruff check src tests skills/code-vouch/scripts

demo:
	bash examples/demo/run_demo.sh
