# Contributing

Thank you for helping improve CodeVouch.

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
pytest -q
ruff check src tests
```

## Contribution priorities

The project values:

1. lower false-positive rates;
2. reproducible evidence;
3. narrow, testable checks;
4. honest uncertainty;
5. compatibility with existing developer workflows.

Avoid features that merely add more model-generated review comments without stronger evidence.

## Pull requests

Include:

- the problem being solved;
- tests for expected behavior and failure modes;
- any security implications;
- examples of the resulting CodeVouch report;
- known limitations or false-positive risks.

Keep pull requests focused. Do not combine unrelated refactors with a feature or bug fix.
