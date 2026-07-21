---
name: code-vouch
description: Verify a human- or AI-authored code change against the task it was supposed to complete. Use when a user asks to review a pull request, commit, diff, coding-agent output, or uncommitted changes for requirement coverage, unintended behavior, scope creep, weakened tests, architecture or API violations, dependency drift, or insufficient evidence before merge. Build an explicit change contract, separate confirmed requirements from repository-derived or inferred rules, run deterministic checks when possible, and produce an evidence-backed CodeVouch report with PASS, FAIL, or UNCERTAIN. Do not use for generic code generation or broad style review unless verification of a specific change is requested.
---

# CodeVouch

Verify a specific code change against its stated intent. Treat executed tests, compiler output, diffs, CI checks, schemas, and repository artifacts as evidence. Treat model reasoning as analysis, never as proof.

## Non-negotiable rules

1. Do not issue a numeric code-health score.
2. Do not claim code was AI-generated unless reliable provenance is supplied.
3. Do not mark a change `PASS` from diff inspection alone.
4. Mark unsupported material claims `UNCERTAIN`.
5. Distinguish authority:
   - `confirmed`: explicitly supplied by a user, issue, specification, API contract, or accepted decision.
   - `repository-derived`: supported by code, tests, docs, configuration, or repeated repository conventions.
   - `inferred`: plausible but not established.
   - `unresolved`: materially unknown.
6. Run deterministic checks before model-based analysis whenever execution is available.
7. Report no more than seven findings. Prioritize correctness, security, data loss, confirmed contract violations, test weakening, and meaningful scope creep.
8. Do not modify code unless the user separately asks for a fix.
9. Never invent acceptance criteria to make a contract complete.
10. A suggested fix is not evidence that the diagnosis is correct.

## Workflow

### 1. Choose the evidence mode

Use the strongest available mode and state its limitations:

- **Local repository:** inspect Git history and execute checks. Run `scripts/collect_evidence.py` when possible.
- **Connected GitHub PR:** inspect the PR, patches, checks, comments, and available workflow evidence. Do not imply local execution occurred.
- **Pasted diff or files:** perform static verification and label runtime claims `unverified`.
- **Task description only:** create a draft contract; do not evaluate an implementation.

### 2. Create the change contract

Identify:

- task identifier, intent, and source
- expected observable behaviors
- protected invariants
- allowed and forbidden scope
- test-integrity policies
- required evidence and which requirement each check directly covers
- unresolved questions

Use `references/change-contract.md`. Record the source and authority of every material rule. A requirement with no reliable source must not be silently treated as confirmed.

### 3. Establish the baseline and patch

Collect, when available:

- base and head revisions
- added, modified, deleted, and renamed files
- line additions and deletions
- direct dependency additions and removals
- test deletion and removed-assertion signals
- public API, schema, migration, permission, configuration, and logging changes
- existing tests and CI results

For a local repository, run:

```bash
python <skill-dir>/scripts/collect_evidence.py \
  --repo <repo-path> \
  --base <base-ref> \
  --head <head-ref> \
  --contract <contract.json> \
  --baseline-contract <trusted-contract.json> \
  --run-checks \
  --ci \
  --output <report.json>
```

Omit `--run-checks` for an inspection-only run. Review contract commands before executing them. The bundled collector does not invoke a shell; each command is executed as an argument list.
Use `--ci` when the report should act as a merge gate: it exits successfully only when the configured gate passes. Use `--baseline-contract` when a trusted contract is available so weakened requirements, evidence mappings, scope, or policies block the gate.

### 4. Verify in this order

1. Compilation and type checks
2. Existing tests
3. Task-specific behavioral tests
4. Static and security checks
5. Scope and dependency checks
6. API, schema, migration, permission, and configuration compatibility
7. Test-integrity checks
8. Repository-context analysis
9. Adversarial counterexamples

Do not replace an unavailable or failed deterministic check with an LLM opinion.

### 5. Evaluate every requirement

Assign exactly one status:

- `verified`: direct, executed evidence supports the requirement.
- `violated`: direct evidence contradicts it.
- `unverified`: evidence is unavailable, indirect, not executed, or insufficient.
- `not_applicable`: explain why the requirement does not apply.

Direct evidence can be a named test and result, compiler output, CI check, exact schema comparison, exact diff location, or reproducible counterexample. A broad passing test suite only verifies a requirement when the contract explicitly maps that check to the requirement and the mapping is credible.

### 6. Inspect unintended change

Check for:

- files outside the agreed scope
- unrelated refactors
- new direct dependencies
- duplicate implementations instead of reuse
- unrequested API, schema, migration, or configuration changes
- deleted tests, removed assertions, weakened expectations, excessive mocking, or fixtures changed to hide failure
- sensitive values added to logs
- error handling or authorization removed

Treat minimality as advisory unless the contract makes it blocking or the extra change creates a concrete risk.

### 7. Assign the verdict

- **FAIL:** a confirmed requirement or invariant is violated, a required check fails, an explicit scope policy is broken, or a material safety/security issue is directly evidenced.
- **UNCERTAIN:** no confirmed violation is proven, but a material requirement remains unverified, execution is unavailable, contract questions remain unresolved, or evidence-to-requirement mapping is weak.
- **PASS:** every confirmed behavior and invariant has credible direct evidence, every required check passed, no material policy violation was found, and no material question remains unresolved.

A static-only review will normally be `UNCERTAIN`, not `PASS`.

### 8. Produce the CodeVouch report

Follow `references/vouch-report.md`. Include:

- verdict and decisive reason
- evidence mode and limitations
- contract summary
- requirement-by-requirement matrix
- prioritized findings
- checks executed
- unverified claims
- smallest next action needed for a reliable merge decision

Use exact paths, lines, tests, commands, CI checks, or counterexamples. Avoid vague comments such as “improve maintainability.”

## Example requests

- “Use CodeVouch to verify this Claude Code patch against PAY-184.”
- “Did this PR change only what the issue requested?”
- “Create a CodeVouch contract before Cursor implements this feature.”
- “Check whether this coding agent weakened tests to make the task pass.”
- “Verify the diff between `main` and my branch.”
- “Tell me what this PR proves versus what it merely claims.”
