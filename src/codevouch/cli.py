"""Command-line interface for CodeVouch."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .collector import collect_report
from .contract import load_contract, write_starter_contract

EXIT_CODES = {"PASS": 0, "FAIL": 1, "UNCERTAIN": 3}


def render_summary(report: dict) -> str:
    lines = [
        f"CodeVouch: {report['verdict']}",
        f"Reason: {report['verdict_reason']}",
        f"Change: {report['base']['ref']} -> {report['head']['ref']}",
        (
            "Diff: "
            f"{report['summary']['files_changed']} files, "
            f"+{report['summary']['lines_added']} / -{report['summary']['lines_deleted']}"
        ),
    ]
    if report["blocking_signals"]:
        lines.append("Blocking signals:")
        lines.extend(f"  - {item}" for item in report["blocking_signals"])
    if report["requirements"]:
        lines.append("Requirements:")
        for item in report["requirements"]:
            lines.append(f"  - {item['id']}: {item['status']} — {item['statement']}")
    if report["evidence"]:
        lines.append("Evidence:")
        for item in report["evidence"]:
            state = "not run" if not item["executed"] else ("passed" if item["passed"] else "failed")
            lines.append(f"  - {item['id']} {item['name']}: {state}")
    return "\n".join(lines)


def render_markdown(report: dict) -> str:
    lines = [
        f"# CodeVouch: {report['verdict']}",
        "",
        f"**Reason:** {report['verdict_reason']}",
        f"**Change:** `{report['base']['ref']}` -> `{report['head']['ref']}`",
        (
            "**Diff:** "
            f"{report['summary']['files_changed']} files, "
            f"+{report['summary']['lines_added']} / -{report['summary']['lines_deleted']}"
        ),
        "",
        f"**Gate:** {'passed' if report['gate']['passed'] else 'blocked'}",
    ]
    if report["gate"]["reasons"]:
        lines.extend(f"- {item}" for item in report["gate"]["reasons"])
    if report["blocking_signals"]:
        lines.extend(["", "## Blocking Signals"])
        lines.extend(f"- {item}" for item in report["blocking_signals"])
    if report["contract_weakening"]:
        lines.extend(["", "## Contract Weakening"])
        lines.extend(f"- {item}" for item in report["contract_weakening"])
    if report["requirements"]:
        lines.extend(["", "## Requirements"])
        for item in report["requirements"]:
            lines.append(f"- `{item['id']}` {item['status']}: {item['statement']}")
    if report["evidence"]:
        lines.extend(["", "## Evidence"])
        for item in report["evidence"]:
            state = "not run" if not item["executed"] else ("passed" if item["passed"] else "failed")
            command = " ".join(item["command"])
            lines.append(f"- `{item['id']}` {item['name']}: {state} (`{command}`)")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="codevouch",
        description="Verify a code change against an explicit task contract and reproducible evidence.",
    )
    parser.add_argument("--version", action="version", version="CodeVouch 0.1.0")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Create a starter CodeVouch contract")
    init_parser.add_argument("--output", default="codevouch.json", help="Contract file path")
    init_parser.add_argument("--force", action="store_true", help="Overwrite an existing file")

    verify = subparsers.add_parser("verify", help="Verify a Git diff against a contract")
    verify.add_argument("--repo", default=".", help="Path to the Git repository")
    verify.add_argument("--base", default="HEAD~1", help="Base Git revision")
    verify.add_argument("--head", default="HEAD", help="Head Git revision")
    verify.add_argument("--contract", help="Path to a JSON CodeVouch contract")
    verify.add_argument(
        "--baseline-contract",
        help="Trusted baseline contract used to detect contract weakening",
    )
    verify.add_argument(
        "--run-checks",
        action="store_true",
        help="Execute evidence commands declared in the contract",
    )
    verify.add_argument("--timeout", type=int, default=300, help="Per-check timeout in seconds")
    verify.add_argument("--output", help="Write the complete JSON report to this path")
    verify.add_argument("--json", action="store_true", help="Print the complete JSON report")
    verify.add_argument("--markdown", action="store_true", help="Print a Markdown PR summary")
    verify.add_argument(
        "--ci",
        action="store_true",
        help="Use gate exit behavior: exit 0 only when the configured gate passes",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "init":
        try:
            path = Path(args.output).resolve()
            write_starter_contract(path, force=args.force)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print(path)
        return 0

    repo = Path(args.repo).resolve()
    if not repo.is_dir():
        print(f"Repository directory does not exist: {repo}", file=sys.stderr)
        return 2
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
    if args.json:
        print(rendered)
    elif args.markdown:
        print(render_markdown(report))
    else:
        print(render_summary(report))
    if args.ci:
        return 0 if report["gate"]["passed"] else 1
    return EXIT_CODES[report["verdict"]]
