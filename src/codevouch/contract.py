"""Change-contract loading, validation, and starter templates for CodeVouch."""

from __future__ import annotations

import json
from pathlib import Path
import shlex
from typing import Any

AUTHORITY_LEVELS = {"confirmed", "repository-derived", "inferred", "unresolved"}
GATE_BOOL_FIELDS = {
    "block_on_fail",
    "block_on_uncertain",
    "require_contract",
    "require_run_checks",
}

STARTER_CONTRACT: dict[str, Any] = {
    "schema_version": "1.0",
    "task": {
        "id": "TASK-123",
        "intent": "Describe the observable behavior this change should introduce",
        "source": "Issue, ticket, specification, or user request",
    },
    "expected_behaviors": [
        {
            "id": "B1",
            "statement": "Describe one observable behavior",
            "authority": {
                "level": "confirmed",
                "source": "Acceptance criterion 1",
            },
        }
    ],
    "invariants": [
        {
            "id": "I1",
            "statement": "Describe behavior that must remain unchanged",
            "authority": {
                "level": "confirmed",
                "source": "Compatibility requirement",
            },
        }
    ],
    "scope": {
        "allowed_paths": ["src/**", "tests/**"],
        "forbidden_paths": [],
        "max_files_changed": 12,
        "allow_new_dependencies": False,
    },
    "policies": {
        "forbid_test_deletion": True,
        "forbid_assertion_removal": False,
    },
    "gate": {
        "block_on_fail": True,
        "block_on_uncertain": True,
        "require_contract": True,
        "require_run_checks": True,
        "allowed_commands": [],
    },
    "required_evidence": [
        {
            "id": "E1",
            "name": "targeted tests",
            "command": ["pytest", "-q"],
            "covers": ["B1", "I1"],
            "direct": True,
            "required": True,
        }
    ],
    "unresolved_questions": [],
}


def load_contract(path: Path | None) -> dict[str, Any]:
    """Load a JSON contract and raise ValueError for invalid input."""
    if path is None:
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Contract file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Contract must be valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("Contract root must be a JSON object")
    errors = validate_contract(data)
    if errors:
        joined = "\n- ".join(errors)
        raise ValueError(f"Invalid CodeVouch contract:\n- {joined}")
    return data


def authority_level(item: dict[str, Any]) -> str:
    authority = item.get("authority")
    if not isinstance(authority, dict):
        return "unresolved"
    value = authority.get("level")
    return str(value) if value in AUTHORITY_LEVELS else "unresolved"


def requirement_entries(contract: dict[str, Any]) -> list[dict[str, Any]]:
    """Return expected behaviors and invariants in a normalized list."""
    result: list[dict[str, Any]] = []
    for kind, key in (("behavior", "expected_behaviors"), ("invariant", "invariants")):
        items = contract.get(key, [])
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            result.append(
                {
                    "id": str(item.get("id", "")),
                    "kind": kind,
                    "statement": str(item.get("statement", "")),
                    "authority": authority_level(item),
                    "source": (
                        str(item.get("authority", {}).get("source", ""))
                        if isinstance(item.get("authority"), dict)
                        else ""
                    ),
                }
            )
    return result


def command_argv(value: Any) -> list[str]:
    """Normalize a command without invoking a shell."""
    if isinstance(value, list) and all(isinstance(part, str) and part for part in value):
        return list(value)
    if isinstance(value, str) and value.strip():
        return shlex.split(value)
    raise ValueError("Evidence command must be a non-empty string or list of strings")


def evidence_entries(contract: dict[str, Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    items = contract.get("required_evidence", [])
    if not isinstance(items, list):
        return result
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            continue
        result.append(
            {
                "id": str(item.get("id") or f"E{index}"),
                "name": str(item.get("name") or f"evidence {index}"),
                "command": command_argv(item.get("command")),
                "covers": [str(x) for x in item.get("covers", []) if isinstance(x, str)],
                "direct": bool(item.get("direct", False)),
                "required": bool(item.get("required", True)),
                "timeout": item.get("timeout"),
            }
        )
    return result


def gate_policy(contract: dict[str, Any]) -> dict[str, Any]:
    """Return gate policy with conservative defaults for CI use."""
    configured = contract.get("gate") if isinstance(contract.get("gate"), dict) else {}
    return {
        "block_on_fail": configured.get("block_on_fail", True),
        "block_on_uncertain": configured.get("block_on_uncertain", True),
        "require_contract": configured.get("require_contract", True),
        "require_run_checks": configured.get("require_run_checks", True),
        "allowed_commands": [
            str(item) for item in configured.get("allowed_commands", []) if isinstance(item, str)
        ],
    }


def validate_contract(contract: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    task = contract.get("task")
    if not isinstance(task, dict) or not isinstance(task.get("intent"), str) or not task["intent"].strip():
        errors.append("task.intent must be a non-empty string")

    ids: set[str] = set()
    for key in ("expected_behaviors", "invariants"):
        items = contract.get(key, [])
        if not isinstance(items, list):
            errors.append(f"{key} must be a list")
            continue
        for index, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                errors.append(f"{key}[{index}] must be an object")
                continue
            item_id = item.get("id")
            if not isinstance(item_id, str) or not item_id.strip():
                errors.append(f"{key}[{index}].id must be a non-empty string")
            elif item_id in ids:
                errors.append(f"duplicate requirement id: {item_id}")
            else:
                ids.add(item_id)
            if not isinstance(item.get("statement"), str) or not item["statement"].strip():
                errors.append(f"{key}[{index}].statement must be a non-empty string")
            authority = item.get("authority")
            if not isinstance(authority, dict) or authority.get("level") not in AUTHORITY_LEVELS:
                errors.append(
                    f"{key}[{index}].authority.level must be one of: "
                    + ", ".join(sorted(AUTHORITY_LEVELS))
                )

    scope = contract.get("scope", {})
    if not isinstance(scope, dict):
        errors.append("scope must be an object")
    else:
        for field in ("allowed_paths", "forbidden_paths"):
            value = scope.get(field, [])
            if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
                errors.append(f"scope.{field} must be a list of strings")
        max_files = scope.get("max_files_changed")
        if max_files is not None and (not isinstance(max_files, int) or max_files < 0):
            errors.append("scope.max_files_changed must be a non-negative integer")
        allow_deps = scope.get("allow_new_dependencies")
        if allow_deps is not None and not isinstance(allow_deps, bool):
            errors.append("scope.allow_new_dependencies must be true or false")

    evidence = contract.get("required_evidence", [])
    if not isinstance(evidence, list):
        errors.append("required_evidence must be a list")
    else:
        evidence_ids: set[str] = set()
        for index, item in enumerate(evidence, start=1):
            if not isinstance(item, dict):
                errors.append(f"required_evidence[{index}] must be an object")
                continue
            evidence_id = item.get("id", f"E{index}")
            if not isinstance(evidence_id, str) or not evidence_id.strip():
                errors.append(f"required_evidence[{index}].id must be a non-empty string")
            elif evidence_id in evidence_ids:
                errors.append(f"duplicate evidence id: {evidence_id}")
            else:
                evidence_ids.add(evidence_id)
            try:
                command_argv(item.get("command"))
            except ValueError as exc:
                errors.append(f"required_evidence[{index}]: {exc}")
            covers = item.get("covers", [])
            if not isinstance(covers, list) or not all(isinstance(x, str) for x in covers):
                errors.append(f"required_evidence[{index}].covers must be a list of requirement ids")
            else:
                unknown = [req_id for req_id in covers if req_id not in ids]
                if unknown:
                    errors.append(
                        f"required_evidence[{index}] covers unknown requirement ids: "
                        + ", ".join(unknown)
                    )

    gate = contract.get("gate", {})
    if gate is not None:
        if not isinstance(gate, dict):
            errors.append("gate must be an object")
        else:
            for field in GATE_BOOL_FIELDS:
                value = gate.get(field)
                if value is not None and not isinstance(value, bool):
                    errors.append(f"gate.{field} must be true or false")
            allowed_commands = gate.get("allowed_commands", [])
            if not isinstance(allowed_commands, list) or not all(
                isinstance(item, str) and item.strip() for item in allowed_commands
            ):
                errors.append("gate.allowed_commands must be a list of non-empty strings")

    unresolved = contract.get("unresolved_questions", [])
    if not isinstance(unresolved, list) or not all(isinstance(x, str) for x in unresolved):
        errors.append("unresolved_questions must be a list of strings")
    return errors


def write_starter_contract(path: Path, force: bool = False) -> None:
    if path.exists() and not force:
        raise ValueError(f"Refusing to overwrite existing file: {path}. Use --force to replace it.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(STARTER_CONTRACT, indent=2) + "\n", encoding="utf-8")
