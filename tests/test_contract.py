from pathlib import Path

import pytest

from codevouch.contract import STARTER_CONTRACT, command_argv, validate_contract, write_starter_contract


def test_starter_contract_is_valid():
    assert validate_contract(STARTER_CONTRACT) == []


def test_contract_rejects_unknown_coverage_id():
    contract = {**STARTER_CONTRACT}
    contract["required_evidence"] = [
        {
            "id": "E1",
            "name": "tests",
            "command": ["pytest", "-q"],
            "covers": ["MISSING"],
            "direct": True,
        }
    ]
    errors = validate_contract(contract)
    assert any("unknown requirement ids" in error for error in errors)


def test_contract_rejects_invalid_gate_policy():
    contract = {**STARTER_CONTRACT, "gate": {"block_on_uncertain": "yes"}}
    errors = validate_contract(contract)
    assert "gate.block_on_uncertain must be true or false" in errors


def test_command_argv_does_not_require_shell():
    assert command_argv("pytest -q tests/unit") == ["pytest", "-q", "tests/unit"]


def test_write_starter_contract_refuses_overwrite(tmp_path: Path):
    path = tmp_path / "codevouch.json"
    write_starter_contract(path)
    with pytest.raises(ValueError):
        write_starter_contract(path)
