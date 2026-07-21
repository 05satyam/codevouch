# CodeVouch change contract

Prefer JSON when the bundled collector will consume the contract.

```json
{
  "schema_version": "1.0",
  "task": {
    "id": "PAY-184",
    "intent": "Add idempotency support to payment creation",
    "source": "Issue PAY-184"
  },
  "expected_behaviors": [
    {
      "id": "B1",
      "statement": "Repeated requests with the same key return the original payment",
      "authority": {
        "level": "confirmed",
        "source": "PAY-184 acceptance criterion 1"
      }
    }
  ],
  "invariants": [
    {
      "id": "I1",
      "statement": "Requests without an idempotency key behave unchanged",
      "authority": {
        "level": "confirmed",
        "source": "Existing API compatibility requirement"
      }
    }
  ],
  "scope": {
    "allowed_paths": ["payments/**", "tests/payments/**"],
    "forbidden_paths": ["notifications/**"],
    "max_files_changed": 8,
    "allow_new_dependencies": false
  },
  "policies": {
    "forbid_test_deletion": true,
    "forbid_assertion_removal": false
  },
  "gate": {
    "block_on_fail": true,
    "block_on_uncertain": true,
    "require_contract": true,
    "require_run_checks": true,
    "allowed_commands": ["pytest"]
  },
  "required_evidence": [
    {
      "id": "E1",
      "name": "payment behavior tests",
      "command": ["pytest", "-q", "tests/payments"],
      "covers": ["B1", "I1"],
      "direct": true,
      "required": true
    }
  ],
  "unresolved_questions": []
}
```

## Authority levels

- `confirmed`: enforce as a merge requirement.
- `repository-derived`: report and cite its source; do not silently elevate it.
- `inferred`: use to guide investigation only.
- `unresolved`: block PASS when material.

## Evidence mapping

- `covers` lists the requirement IDs a check is intended to verify.
- `direct: true` means a passing execution may mark those requirements verified.
- Use `direct: false` for broad supporting checks such as the full regression suite when it does not specifically prove the requirement.
- Review mappings critically. A contract author can overstate what a test proves.

## Gate policy

- `block_on_fail`: a `FAIL` verdict blocks the gate.
- `block_on_uncertain`: missing evidence or unresolved requirements block the gate.
- `require_contract`: a gate run must include a contract.
- `require_run_checks`: required evidence must be executed.
- `allowed_commands`: optional executable allowlist for evidence commands. Match either the full command path or executable name.

## Contract quality rules

- State observable behavior rather than implementation preference.
- Keep every behavior and invariant atomic.
- Include negative, concurrency, error, authorization, and compatibility behavior when relevant.
- Separate allowed scope from required implementation details.
- Record the source of every material rule.
- Leave unknown facts in `unresolved_questions`; do not guess.
