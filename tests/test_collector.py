import json
from pathlib import Path
import subprocess
import sys

from codevouch.collector import (
    collect_report,
    detect_contract_weakening,
    evaluate_requirements,
    evaluate_scope,
    is_test_file,
    parse_dependencies,
    path_matches,
)


def run(cwd: Path, *args: str) -> None:
    subprocess.run(list(args), cwd=cwd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def init_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    run(repo, "git", "init", "-q")
    run(repo, "git", "config", "user.email", "test@example.com")
    run(repo, "git", "config", "user.name", "CodeVouch Test")
    (repo / "src").mkdir()
    (repo / "tests").mkdir()
    (repo / "src" / "maths.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (repo / "tests" / "test_maths.py").write_text(
        "from src.maths import add\n\ndef test_add():\n    assert add(1, 2) == 3\n",
        encoding="utf-8",
    )
    run(repo, "git", "add", ".")
    run(repo, "git", "commit", "-qm", "base")
    return repo


def contract(command: list[str], covers: list[str] | None = None) -> dict:
    return {
        "schema_version": "1.0",
        "task": {"id": "T1", "intent": "Keep addition correct", "source": "test"},
        "expected_behaviors": [
            {
                "id": "B1",
                "statement": "add returns the sum",
                "authority": {"level": "confirmed", "source": "test"},
            }
        ],
        "invariants": [],
        "scope": {
            "allowed_paths": ["src/**", "tests/**"],
            "forbidden_paths": [],
            "max_files_changed": 4,
            "allow_new_dependencies": False,
        },
        "policies": {"forbid_test_deletion": True, "forbid_assertion_removal": False},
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
                "name": "behavior check",
                "command": command,
                "covers": covers if covers is not None else ["B1"],
                "direct": True,
                "required": True,
            }
        ],
        "unresolved_questions": [],
    }


def test_path_matches_glob():
    assert path_matches("payments/service.py", ["payments/**"])
    assert not path_matches("notifications/email.py", ["payments/**"])


def test_is_test_file():
    assert is_test_file("tests/payments/test_create.py")
    assert is_test_file("src/payment.spec.ts")
    assert not is_test_file("src/payment.py")


def test_parse_package_json_dependencies():
    content = json.dumps(
        {"dependencies": {"fastapi": "1"}, "devDependencies": {"vitest": "1"}}
    )
    assert parse_dependencies("package.json", content) == {"fastapi", "vitest"}


def test_scope_detects_outside_path_and_dependency_violation():
    changed = [
        {"status": "M", "path": "payments/service.py"},
        {"status": "M", "path": "notifications/email.py"},
    ]
    sample_contract = {
        "scope": {
            "allowed_paths": ["payments/**"],
            "forbidden_paths": ["notifications/**"],
            "max_files_changed": 1,
            "allow_new_dependencies": False,
        }
    }
    result = evaluate_scope(
        changed,
        sample_contract,
        {"added_direct_dependencies": [{"path": "pyproject.toml", "name": "new-lib"}]},
    )
    assert result["outside_allowed_paths"] == ["notifications/email.py"]
    assert result["forbidden_paths_touched"] == ["notifications/email.py"]
    assert result["too_many_files"] is True
    assert result["possible_new_dependency_violation"] is True


def test_requirement_mapping_needs_direct_evidence():
    sample_contract = contract(["true"])
    results = [
        {
            "id": "E1",
            "name": "check",
            "command": ["true"],
            "covers": ["B1"],
            "direct": False,
            "required": True,
            "executed": True,
            "passed": True,
        }
    ]
    matrix = evaluate_requirements(sample_contract, results)
    assert matrix[0]["status"] == "unverified"


def test_disallowed_required_evidence_blocks_report(tmp_path: Path):
    repo = init_repo(tmp_path)
    (repo / "src" / "maths.py").write_text(
        "def add(a, b):\n    return sum((a, b))\n", encoding="utf-8"
    )
    run(repo, "git", "add", ".")
    run(repo, "git", "commit", "-qm", "change")
    sample_contract = contract(
        [sys.executable, "-c", "from src.maths import add; assert add(1, 2) == 3"]
    )
    sample_contract["gate"]["allowed_commands"] = ["pytest"]
    report = collect_report(repo, "HEAD~1", "HEAD", sample_contract, run_checks=True)
    assert report["verdict"] == "FAIL"
    assert "required evidence command is not allowlisted" in report["blocking_signals"]
    assert report["evidence"][0]["executed"] is False


def test_contract_weakening_detects_removed_requirement_and_evidence():
    baseline = contract(["pytest", "-q"])
    current = contract(["pytest", "-q"])
    current["expected_behaviors"] = []
    current["required_evidence"] = []
    findings = detect_contract_weakening(baseline, current)
    assert "requirement removed: B1" in findings
    assert "evidence removed: E1" in findings


def test_collect_report_passes_with_mapped_direct_evidence(tmp_path: Path):
    repo = init_repo(tmp_path)
    (repo / "src" / "maths.py").write_text(
        "def add(a, b):\n    return sum((a, b))\n", encoding="utf-8"
    )
    run(repo, "git", "add", ".")
    run(repo, "git", "commit", "-qm", "change")
    report = collect_report(
        repo,
        "HEAD~1",
        "HEAD",
        contract([sys.executable, "-c", "from src.maths import add; assert add(1, 2) == 3"]),
        run_checks=True,
    )
    assert report["verdict"] == "PASS"
    assert report["requirements"][0]["status"] == "verified"


def test_collect_report_fails_on_scope_creep(tmp_path: Path):
    repo = init_repo(tmp_path)
    (repo / "docs").mkdir()
    (repo / "docs" / "unexpected.md").write_text("scope creep\n", encoding="utf-8")
    run(repo, "git", "add", ".")
    run(repo, "git", "commit", "-qm", "change")
    report = collect_report(
        repo,
        "HEAD~1",
        "HEAD",
        contract([sys.executable, "-c", "print('ok')"]),
        run_checks=True,
    )
    assert report["verdict"] == "FAIL"
    assert "changed files outside allowed scope" in report["blocking_signals"]


def test_collect_report_is_uncertain_when_checks_not_run(tmp_path: Path):
    repo = init_repo(tmp_path)
    (repo / "src" / "maths.py").write_text(
        "def add(a, b):\n    return sum((a, b))\n", encoding="utf-8"
    )
    run(repo, "git", "add", ".")
    run(repo, "git", "commit", "-qm", "change")
    report = collect_report(
        repo,
        "HEAD~1",
        "HEAD",
        contract([sys.executable, "-c", "print('ok')"]),
        run_checks=False,
    )
    assert report["verdict"] == "UNCERTAIN"
