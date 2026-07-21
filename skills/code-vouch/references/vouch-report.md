# CodeVouch report format

Use this structure unless the user requests machine-readable JSON.

```markdown
# CodeVouch: [task or change]

## Verdict: PASS | FAIL | UNCERTAIN
[One sentence with the decisive reason.]

## Gate
- Status: passed | blocked
- Blocking reasons: ...

## Evidence boundary
- Mode: local execution | connected PR | static diff | contract only
- Base → head: [refs if known]
- Limitations: [what could not be inspected or executed]

## Contract
- Intent: ...
- Confirmed behaviors: ...
- Confirmed invariants: ...
- Repository-derived rules: ...
- Unresolved questions: ...

## Verification matrix
| ID | Requirement | Authority | Status | Evidence |
|---|---|---|---|---|
| B1 | ... | confirmed | verified | `test_name` passed |
| I1 | ... | confirmed | unverified | runtime unavailable |

## Findings
### [Severity] [Short finding]
- Status: violated | unverified | advisory
- Claim: ...
- Evidence: ...
- Reproduce: `command` or exact location
- Impact: ...
- Action: ...

## Checks executed
| Check | Result | Evidence |
|---|---|---|
| `pytest -q` | passed | 128 passed |

## Unverified claims
- ...

## Next action
[The smallest action needed to reach a reliable merge decision.]
```

## Finding discipline

- Include at most seven findings.
- Lead with merge-blocking findings.
- Do not report style preferences without repository authority or measurable impact.
- Use `UNCERTAIN` when execution or context is missing.
- Do not call a change safe merely because existing tests pass.
