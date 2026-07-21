#!/usr/bin/env python3
"""Standalone CodeVouch evidence collector bundled with the ChatGPT skill."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from collector import collect_report
from contract import load_contract

EXIT_CODES = {"PASS": 0, "FAIL": 1, "UNCERTAIN": 3}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify a local Git change against a CodeVouch JSON contract."
    )
    parser.add_argument("--repo", default=".")
    parser.add_argument("--base", default="HEAD~1")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--contract")
    parser.add_argument("--baseline-contract")
    parser.add_argument("--run-checks", action="store_true")
    parser.add_argument("--ci", action="store_true")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--output")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    try:
        contract = load_contract(Path(args.contract).resolve() if args.contract else None)
        baseline_contract = (
            load_contract(Path(args.baseline_contract).resolve()) if args.baseline_contract else None
        )
        report = collect_report(
            repo=repo,
            base=args.base,
            head=args.head,
            contract=contract,
            baseline_contract=baseline_contract,
            run_checks=args.run_checks,
            timeout=args.timeout,
        )
    except (RuntimeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2

    rendered = json.dumps(report, indent=2)
    if args.output:
        output = Path(args.output).resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered + "\n", encoding="utf-8")
        print(output)
    else:
        print(rendered)
    if args.ci:
        return 0 if report["gate"]["passed"] else 1
    return EXIT_CODES[report["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
