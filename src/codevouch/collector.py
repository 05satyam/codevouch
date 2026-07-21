"""Collect deterministic evidence and evaluate a CodeVouch change contract."""

from __future__ import annotations

import fnmatch
import json
from pathlib import Path
import re
import subprocess
import time
from typing import Any

from .contract import evidence_entries, gate_policy, requirement_entries

MANIFEST_NAMES = {
    "package.json",
    "requirements.txt",
    "requirements-dev.txt",
    "pyproject.toml",
    "Pipfile",
    "go.mod",
    "Cargo.toml",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
}

LOCKFILE_NAMES = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "poetry.lock",
    "Pipfile.lock",
    "go.sum",
    "Cargo.lock",
}

TEST_PATTERNS = (
    "test_*.py",
    "*_test.py",
    "*.test.ts",
    "*.test.tsx",
    "*.spec.ts",
    "*.spec.tsx",
    "*.test.js",
    "*.spec.js",
)

ASSERT_TOKENS = (
    "assert ",
    "assert(",
    "expect(",
    "should.",
    "self.assert",
    "require.",
)


def run_process(command: list[str], cwd: Path, timeout: int) -> dict[str, Any]:
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command,
            cwd=str(cwd),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
        return {
            "exit_code": completed.returncode,
            "passed": completed.returncode == 0,
            "duration_seconds": round(time.monotonic() - started, 3),
            "stdout": completed.stdout[-8000:],
            "stderr": completed.stderr[-8000:],
            "timed_out": False,
        }
    except FileNotFoundError as exc:
        return {
            "exit_code": None,
            "passed": False,
            "duration_seconds": round(time.monotonic() - started, 3),
            "stdout": "",
            "stderr": str(exc),
            "timed_out": False,
        }
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return {
            "exit_code": None,
            "passed": False,
            "duration_seconds": round(time.monotonic() - started, 3),
            "stdout": stdout[-8000:],
            "stderr": stderr[-8000:],
            "timed_out": True,
        }


def git(repo: Path, args: list[str], timeout: int = 60) -> str:
    result = run_process(["git", *args], repo, timeout)
    if not result["passed"]:
        detail = result["stderr"] or result["stdout"]
        raise RuntimeError(f"git {' '.join(args)} failed: {str(detail).strip()}")
    return str(result["stdout"])


def git_show(repo: Path, ref: str, path: str) -> str | None:
    result = run_process(["git", "show", f"{ref}:{path}"], repo, 60)
    return str(result["stdout"]) if result["passed"] else None


def parse_name_status(text: str) -> list[dict[str, Any]]:
    files: list[dict[str, Any]] = []
    for raw in text.splitlines():
        if not raw.strip():
            continue
        parts = raw.split("\t")
        status = parts[0]
        if (status.startswith("R") or status.startswith("C")) and len(parts) >= 3:
            files.append(
                {
                    "status": status[0],
                    "similarity": status[1:] or None,
                    "old_path": parts[1],
                    "path": parts[2],
                }
            )
        elif len(parts) >= 2:
            files.append({"status": status[0], "path": parts[1]})
    return files


def parse_numstat(text: str) -> dict[str, dict[str, int | None]]:
    stats: dict[str, dict[str, int | None]] = {}
    for raw in text.splitlines():
        parts = raw.split("\t")
        if len(parts) < 3:
            continue
        added = None if parts[0] == "-" else int(parts[0])
        deleted = None if parts[1] == "-" else int(parts[1])
        stats[parts[-1]] = {"added": added, "deleted": deleted}
    return stats


def path_matches(path: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(path, pattern) for pattern in patterns)


def is_test_file(path: str) -> bool:
    normalized = path.replace("\\", "/")
    name = normalized.rsplit("/", 1)[-1]
    return (
        "/tests/" in f"/{normalized}"
        or normalized.startswith("tests/")
        or any(fnmatch.fnmatch(name, pattern) for pattern in TEST_PATTERNS)
    )


def removed_assertions(diff_text: str) -> list[dict[str, str]]:
    current_file: str | None = None
    findings: list[dict[str, str]] = []
    for line in diff_text.splitlines():
        if line.startswith("+++ b/"):
            current_file = line[6:]
            continue
        if not current_file or not is_test_file(current_file):
            continue
        if line.startswith("-") and not line.startswith("---"):
            lowered = line[1:].lower()
            if any(token.lower() in lowered for token in ASSERT_TOKENS):
                findings.append({"path": current_file, "line": line[1:].strip()[:500]})
    return findings


def _normalize_package_name(value: str) -> str:
    return re.split(r"[<>=!~\[\s;]", value.strip(), maxsplit=1)[0].lower().replace("_", "-")


def parse_dependencies(path: str, content: str | None) -> set[str]:
    """Extract direct dependency names from common manifests when possible."""
    if content is None:
        return set()
    name = Path(path).name
    try:
        if name == "package.json":
            data = json.loads(content)
            result: set[str] = set()
            for key in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
                section = data.get(key, {})
                if isinstance(section, dict):
                    result.update(str(dep) for dep in section)
            return result
        if name.startswith("requirements") and name.endswith(".txt"):
            result = set()
            for raw in content.splitlines():
                line = raw.strip()
                if not line or line.startswith(("#", "-")):
                    continue
                dep = _normalize_package_name(line)
                if dep:
                    result.add(dep)
            return result
        if name in {"pyproject.toml", "Cargo.toml"}:
            import tomllib

            data = tomllib.loads(content)
            result = set()
            if name == "pyproject.toml":
                project = data.get("project", {})
                if isinstance(project, dict):
                    deps = project.get("dependencies", [])
                    if isinstance(deps, list):
                        result.update(_normalize_package_name(str(dep)) for dep in deps)
                    optional = project.get("optional-dependencies", {})
                    if isinstance(optional, dict):
                        for values in optional.values():
                            if isinstance(values, list):
                                result.update(_normalize_package_name(str(dep)) for dep in values)
                poetry = data.get("tool", {}).get("poetry", {}) if isinstance(data.get("tool"), dict) else {}
                if isinstance(poetry, dict):
                    deps = poetry.get("dependencies", {})
                    if isinstance(deps, dict):
                        result.update(str(dep).lower() for dep in deps if str(dep).lower() != "python")
                    groups = poetry.get("group", {})
                    if isinstance(groups, dict):
                        for group in groups.values():
                            if isinstance(group, dict) and isinstance(group.get("dependencies"), dict):
                                result.update(str(dep).lower() for dep in group["dependencies"])
            else:
                for key in ("dependencies", "dev-dependencies", "build-dependencies"):
                    section = data.get(key, {})
                    if isinstance(section, dict):
                        result.update(str(dep) for dep in section)
            return {dep for dep in result if dep}
        if name == "go.mod":
            result = set()
            in_block = False
            for raw in content.splitlines():
                line = raw.strip()
                if line == "require (":
                    in_block = True
                    continue
                if in_block and line == ")":
                    in_block = False
                    continue
                if line.startswith("require "):
                    parts = line.split()
                    if len(parts) >= 2:
                        result.add(parts[1])
                elif in_block and line and not line.startswith("//"):
                    result.add(line.split()[0])
            return result
    except (ValueError, TypeError):
        return set()
    return set()


def dependency_changes(repo: Path, base: str, head: str, files: list[dict[str, Any]]) -> dict[str, Any]:
    changed_manifests: list[str] = []
    changed_lockfiles: list[str] = []
    added: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    for item in files:
        path = item.get("path")
        if not isinstance(path, str):
            continue
        name = Path(path).name
        if name in LOCKFILE_NAMES:
            changed_lockfiles.append(path)
            continue
        if name not in MANIFEST_NAMES:
            continue
        changed_manifests.append(path)
        before = parse_dependencies(path, git_show(repo, base, path))
        after = parse_dependencies(path, git_show(repo, head, path))
        for dep in sorted(after - before):
            added.append({"path": path, "name": dep})
        for dep in sorted(before - after):
            removed.append({"path": path, "name": dep})
    return {
        "changed_manifests": changed_manifests,
        "changed_lockfiles": changed_lockfiles,
        "added_direct_dependencies": added,
        "removed_direct_dependencies": removed,
    }


def evaluate_scope(
    changed_files: list[dict[str, Any]],
    contract: dict[str, Any],
    dependency_result: dict[str, Any],
) -> dict[str, Any]:
    scope = contract.get("scope") if isinstance(contract.get("scope"), dict) else {}
    paths = [str(item.get("path")) for item in changed_files if item.get("path")]
    allowed = [str(x) for x in scope.get("allowed_paths", []) if isinstance(x, str)]
    forbidden = [str(x) for x in scope.get("forbidden_paths", []) if isinstance(x, str)]
    outside_allowed = [] if not allowed else [path for path in paths if not path_matches(path, allowed)]
    forbidden_touched = [path for path in paths if path_matches(path, forbidden)]
    max_files = scope.get("max_files_changed")
    too_many_files = isinstance(max_files, int) and len(paths) > max_files
    allow_new_dependencies = scope.get("allow_new_dependencies")
    dependency_violation = (
        allow_new_dependencies is False and bool(dependency_result["added_direct_dependencies"])
    )
    return {
        "allowed_paths": allowed,
        "forbidden_paths": forbidden,
        "outside_allowed_paths": outside_allowed,
        "forbidden_paths_touched": forbidden_touched,
        "max_files_changed": max_files,
        "actual_files_changed": len(paths),
        "too_many_files": too_many_files,
        "allow_new_dependencies": allow_new_dependencies,
        "possible_new_dependency_violation": dependency_violation,
    }


def command_is_allowed(command: list[str], allowed_commands: list[str]) -> bool:
    if not allowed_commands:
        return True
    executable = Path(command[0]).name
    return command[0] in allowed_commands or executable in allowed_commands


def execute_evidence(
    contract: dict[str, Any],
    repo: Path,
    run_checks: bool,
    default_timeout: int,
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    policy = gate_policy(contract)
    allowed_commands = policy["allowed_commands"]
    for entry in evidence_entries(contract):
        command_allowed = command_is_allowed(entry["command"], allowed_commands)
        result: dict[str, Any] = {
            "id": entry["id"],
            "name": entry["name"],
            "command": entry["command"],
            "covers": entry["covers"],
            "direct": entry["direct"],
            "required": entry["required"],
            "executed": run_checks and command_allowed,
            "command_allowed": command_allowed,
        }
        if run_checks and command_allowed:
            timeout = entry["timeout"] if isinstance(entry["timeout"], int) else default_timeout
            result.update(run_process(entry["command"], repo, timeout))
        elif run_checks and not command_allowed:
            result.update(
                {
                    "exit_code": None,
                    "passed": False,
                    "duration_seconds": 0.0,
                    "stdout": "",
                    "stderr": "evidence command is not allowed by gate.allowed_commands",
                    "timed_out": False,
                }
            )
        else:
            result.update(
                {
                    "exit_code": None,
                    "passed": None,
                    "duration_seconds": 0.0,
                    "stdout": "",
                    "stderr": "",
                    "timed_out": False,
                }
            )
        results.append(result)
    return results


def evaluate_requirements(
    contract: dict[str, Any], command_results: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    matrix: list[dict[str, Any]] = []
    for requirement in requirement_entries(contract):
        evidence = [
            result
            for result in command_results
            if requirement["id"] in result["covers"] and result["direct"]
        ]
        executed = [result for result in evidence if result["executed"]]
        failed = [result for result in executed if result["passed"] is False]
        passed = [result for result in executed if result["passed"] is True]
        if failed:
            status = "violated"
            reason = "directly mapped evidence failed"
        elif passed:
            status = "verified"
            reason = "directly mapped evidence passed"
        else:
            status = "unverified"
            reason = "no executed direct evidence mapped to this requirement"
        matrix.append(
            {
                **requirement,
                "status": status,
                "evidence_ids": [result["id"] for result in evidence],
                "reason": reason,
            }
        )
    return matrix


def _requirements_by_id(contract: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in requirement_entries(contract)}


def _evidence_by_id(contract: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in evidence_entries(contract)}


def detect_contract_weakening(
    baseline_contract: dict[str, Any] | None,
    contract: dict[str, Any],
) -> list[str]:
    if not baseline_contract:
        return []
    findings: list[str] = []
    baseline_requirements = _requirements_by_id(baseline_contract)
    current_requirements = _requirements_by_id(contract)
    for req_id, baseline in baseline_requirements.items():
        current = current_requirements.get(req_id)
        if current is None:
            findings.append(f"requirement removed: {req_id}")
            continue
        if baseline["statement"] != current["statement"]:
            findings.append(f"requirement statement changed: {req_id}")
        if baseline["authority"] == "confirmed" and current["authority"] != "confirmed":
            findings.append(f"confirmed requirement weakened: {req_id}")

    baseline_evidence = _evidence_by_id(baseline_contract)
    current_evidence = _evidence_by_id(contract)
    for evidence_id, baseline in baseline_evidence.items():
        current = current_evidence.get(evidence_id)
        if current is None:
            findings.append(f"evidence removed: {evidence_id}")
            continue
        if baseline["required"] and not current["required"]:
            findings.append(f"required evidence made optional: {evidence_id}")
        if baseline["direct"] and not current["direct"]:
            findings.append(f"direct evidence made indirect: {evidence_id}")
        if baseline["covers"] != current["covers"]:
            findings.append(f"evidence coverage changed: {evidence_id}")
        if baseline["command"] != current["command"]:
            findings.append(f"evidence command changed: {evidence_id}")

    baseline_scope = baseline_contract.get("scope", {})
    current_scope = contract.get("scope", {})
    if isinstance(baseline_scope, dict) and isinstance(current_scope, dict):
        if baseline_scope.get("allowed_paths", []) != current_scope.get("allowed_paths", []):
            findings.append("allowed paths changed")
        removed_forbidden = set(baseline_scope.get("forbidden_paths", [])) - set(
            current_scope.get("forbidden_paths", [])
        )
        if removed_forbidden:
            findings.append("forbidden paths removed")
        baseline_max = baseline_scope.get("max_files_changed")
        current_max = current_scope.get("max_files_changed")
        if isinstance(baseline_max, int) and (
            not isinstance(current_max, int) or current_max > baseline_max
        ):
            findings.append("maximum changed-file limit widened")
        if baseline_scope.get("allow_new_dependencies") is False and (
            current_scope.get("allow_new_dependencies") is not False
        ):
            findings.append("new dependency policy weakened")

    baseline_policies = baseline_contract.get("policies", {})
    current_policies = contract.get("policies", {})
    if isinstance(baseline_policies, dict) and isinstance(current_policies, dict):
        for field in ("forbid_test_deletion", "forbid_assertion_removal"):
            if baseline_policies.get(field) is True and current_policies.get(field) is not True:
                findings.append(f"policy weakened: {field}")
    return findings


def determine_verdict(
    contract: dict[str, Any],
    blocking_signals: list[str],
    command_results: list[dict[str, Any]],
    requirement_matrix: list[dict[str, Any]],
) -> tuple[str, str]:
    if blocking_signals:
        return "FAIL", blocking_signals[0]
    required_failures = [
        result
        for result in command_results
        if result["required"] and result["executed"] and result["passed"] is False
    ]
    if required_failures:
        return "FAIL", f"required evidence failed: {required_failures[0]['name']}"
    confirmed_violations = [
        item
        for item in requirement_matrix
        if item["authority"] == "confirmed" and item["status"] == "violated"
    ]
    if confirmed_violations:
        return "FAIL", f"confirmed requirement violated: {confirmed_violations[0]['id']}"
    unresolved = contract.get("unresolved_questions", []) if contract else []
    if unresolved:
        return "UNCERTAIN", "material contract questions remain unresolved"
    confirmed_unverified = [
        item
        for item in requirement_matrix
        if item["authority"] == "confirmed" and item["status"] != "verified"
    ]
    if confirmed_unverified:
        return "UNCERTAIN", f"confirmed requirement is unverified: {confirmed_unverified[0]['id']}"
    required_not_run = [result for result in command_results if result["required"] and not result["executed"]]
    if required_not_run:
        return "UNCERTAIN", "required evidence commands were not executed"
    if not contract:
        return "UNCERTAIN", "no change contract was supplied"
    return "PASS", "all confirmed requirements have direct passing evidence"


def evaluate_gate(contract: dict[str, Any], run_checks: bool, verdict: str) -> dict[str, Any]:
    policy = gate_policy(contract)
    reasons: list[str] = []
    if policy["require_contract"] and not contract:
        reasons.append("contract is required")
    if policy["require_run_checks"] and not run_checks:
        reasons.append("evidence execution is required")
    if verdict == "FAIL" and policy["block_on_fail"]:
        reasons.append("verdict is FAIL")
    if verdict == "UNCERTAIN" and policy["block_on_uncertain"]:
        reasons.append("verdict is UNCERTAIN")
    return {
        "passed": not reasons,
        "blocked": bool(reasons),
        "reasons": reasons,
        "policy": policy,
    }


def collect_report(
    repo: Path,
    base: str,
    head: str,
    contract: dict[str, Any],
    baseline_contract: dict[str, Any] | None = None,
    run_checks: bool = False,
    timeout: int = 300,
) -> dict[str, Any]:
    git(repo, ["rev-parse", "--is-inside-work-tree"])
    base_sha = git(repo, ["rev-parse", base]).strip()
    head_sha = git(repo, ["rev-parse", head]).strip()
    name_status = git(repo, ["diff", "--name-status", base, head])
    numstat_text = git(repo, ["diff", "--numstat", base, head])
    diff_text = git(repo, ["diff", "--no-ext-diff", "--unified=3", base, head], timeout=120)

    files = parse_name_status(name_status)
    stats = parse_numstat(numstat_text)
    for item in files:
        path = item.get("path")
        if isinstance(path, str) and path in stats:
            item.update(stats[path])

    deleted_tests = [
        str(item["path"])
        for item in files
        if item.get("status") == "D"
        and isinstance(item.get("path"), str)
        and is_test_file(str(item["path"]))
    ]
    changed_tests = [
        str(item["path"])
        for item in files
        if isinstance(item.get("path"), str) and is_test_file(str(item["path"]))
    ]
    assertion_removals = removed_assertions(diff_text)
    deps = dependency_changes(repo, base, head, files)
    scope_result = evaluate_scope(files, contract, deps)
    command_results = execute_evidence(contract, repo, run_checks, timeout)
    requirement_matrix = evaluate_requirements(contract, command_results)

    policies = contract.get("policies") if isinstance(contract.get("policies"), dict) else {}
    blocking_signals: list[str] = []
    if scope_result["outside_allowed_paths"]:
        blocking_signals.append("changed files outside allowed scope")
    if scope_result["forbidden_paths_touched"]:
        blocking_signals.append("forbidden paths changed")
    if scope_result["too_many_files"]:
        blocking_signals.append("maximum changed-file count exceeded")
    if scope_result["possible_new_dependency_violation"]:
        blocking_signals.append("new direct dependency found while dependencies are disallowed")
    if deleted_tests and policies.get("forbid_test_deletion", True):
        blocking_signals.append("test files deleted")
    if assertion_removals and policies.get("forbid_assertion_removal", False):
        blocking_signals.append("test assertion lines removed")
    disallowed_commands = [
        result["id"]
        for result in command_results
        if result["required"] and not result.get("command_allowed", True)
    ]
    if disallowed_commands:
        blocking_signals.append("required evidence command is not allowlisted")
    contract_weakening = detect_contract_weakening(baseline_contract, contract)
    if contract_weakening:
        blocking_signals.append("contract weakened compared with baseline")

    verdict, verdict_reason = determine_verdict(
        contract, blocking_signals, command_results, requirement_matrix
    )
    gate_result = evaluate_gate(contract, run_checks, verdict)
    return {
        "schema_version": "1.0",
        "tool": "CodeVouch",
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "evidence_boundary": {
            "mode": "local-execution" if run_checks else "local-static",
            "commands_executed": run_checks,
            "allowed_commands": gate_result["policy"]["allowed_commands"],
            "note": (
                "Command-to-requirement coverage is declared by the contract. "
                "Review that mapping before treating a PASS as authoritative."
            ),
        },
        "repository": str(repo),
        "base": {"ref": base, "sha": base_sha},
        "head": {"ref": head, "sha": head_sha},
        "task": contract.get("task", {}) if contract else {},
        "summary": {
            "files_changed": len(files),
            "lines_added": sum(item.get("added") or 0 for item in files),
            "lines_deleted": sum(item.get("deleted") or 0 for item in files),
            "test_files_changed": len(changed_tests),
            "checks_declared": len(command_results),
            "checks_executed": sum(1 for result in command_results if result["executed"]),
        },
        "changed_files": files,
        "scope": scope_result,
        "dependencies": deps,
        "test_integrity_signals": {
            "changed_test_files": changed_tests,
            "deleted_test_files": deleted_tests,
            "removed_assertion_lines": assertion_removals,
        },
        "requirements": requirement_matrix,
        "evidence": command_results,
        "contract_weakening": contract_weakening,
        "blocking_signals": blocking_signals,
        "gate": gate_result,
        "unresolved_questions": contract.get("unresolved_questions", []) if contract else [],
    }
