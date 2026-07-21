<div align="center">

# CodeVouch

### Every change should prove itself.

**Evidence-backed verification for human- and AI-written code changes.**

[![CI](https://github.com/satyammittal/codevouch/actions/workflows/ci.yml/badge.svg)](https://github.com/satyammittal/codevouch/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-pre--alpha-orange.svg)](#project-status)

</div>

## Why CodeVouch?

A coding agent can produce a patch that compiles and passes the existing test suite while still:

- changing behavior outside the task;
- touching unrelated or forbidden files;
- weakening tests or deleting assertions;
- adding an unnecessary dependency;
- breaking a protected API, schema, permission, or architecture invariant;
- leaving important claims unverified.

Most review tools ask:

> Does this diff look reasonable?

CodeVouch asks a narrower question:

> **Did this change do what it claimed, preserve what it promised, and provide evidence for both?**

CodeVouch evaluates a specific change against an explicit **change contract** and returns:

- **PASS** — every confirmed requirement has credible direct evidence;
- **FAIL** — a required check, confirmed requirement, or explicit policy is violated;
- **UNCERTAIN** — the evidence is incomplete or a material question remains unresolved.

No arbitrary health score. No claim of certainty from reading a diff alone.

## What is included

This repository contains two usable pieces:

1. **CodeVouch CLI** — collects Git evidence, checks scope and test-integrity signals, runs declared evidence commands, and creates a JSON verification report.
2. **CodeVouch ChatGPT skill** — guides ChatGPT through contract creation, evidence collection, requirement-by-requirement verification, and an honest merge verdict.

```text
Task / issue / prompt
        |
        v
+------------------------+
|    Change contract     |
| behavior + invariants  |
| scope + evidence map   |
+-----------+------------+
            |
            v
+------------------------+
| Deterministic evidence |
| git + tests + types    |
| lint + security        |
+-----------+------------+
            |
            v
+------------------------+
| Requirement matrix     |
| verified / violated /  |
| unverified             |
+-----------+------------+
            |
            v
 PASS / FAIL / UNCERTAIN
```

## Quick start

### Install from source

```bash
git clone https://github.com/satyammittal/codevouch.git
cd codevouch
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

### Create a starter contract

```bash
codevouch init --output codevouch.json
```

Edit the generated contract so it reflects the real task, protected invariants, allowed scope, and evidence commands.

### Inspect a change without executing commands

```bash
codevouch verify \
  --repo ./my-project \
  --base main \
  --head feature/idempotency \
  --contract ./codevouch.json
```

This normally returns `UNCERTAIN` unless it finds a direct violation. CodeVouch does not pretend that unexecuted tests passed.

### Run the declared evidence checks

```bash
codevouch verify \
  --repo ./my-project \
  --base main \
  --head feature/idempotency \
  --contract ./codevouch.json \
  --run-checks \
  --output codevouch-report.json
```

Review every command before running it. CodeVouch executes commands directly as argument lists and does not invoke a shell.

### Use as a lightweight CI gate

```bash
codevouch verify \
  --repo . \
  --base origin/main \
  --head HEAD \
  --contract ./codevouch.json \
  --baseline-contract ./main-codevouch.json \
  --run-checks \
  --ci \
  --markdown
```

In CI mode, CodeVouch exits successfully only when the configured gate passes. The default gate blocks `FAIL`, blocks `UNCERTAIN`, requires a contract, and requires declared evidence commands to run.

Contracts can restrict executable evidence commands:

```json
{
  "gate": {
    "block_on_fail": true,
    "block_on_uncertain": true,
    "require_contract": true,
    "require_run_checks": true,
    "allowed_commands": ["pytest", "ruff", "npm"]
  }
}
```

When `--baseline-contract` is supplied, CodeVouch blocks changes that weaken the trusted contract by removing requirements, making required evidence optional, changing evidence coverage, widening scope limits, or disabling protection policies.

See [docs/integrations.md](docs/integrations.md) for Codex, Cursor, and GitHub Actions usage. A Cursor rule is included at [.cursor/rules/codevouch.mdc](.cursor/rules/codevouch.mdc), and a production-gate contract template is available at [examples/contracts/production-gate.json](examples/contracts/production-gate.json).

## Example contract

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

The `covers` mapping is important. A passing check marks a requirement verified only when:

- the contract maps the check to that requirement;
- `direct` is `true`;
- the command actually ran and passed.

CodeVouch reports the mapping in its evidence boundary because a poorly chosen test can overstate what it proves.

## Example output

```text
CodeVouch: FAIL
Reason: changed files outside allowed scope
Change: main -> feature/idempotency
Diff: 6 files, +184 / -19
Blocking signals:
  - changed files outside allowed scope
Requirements:
  - B1: verified — repeated requests return the original payment
  - I1: verified — requests without a key behave unchanged
Evidence:
  - E1 payment behavior tests: passed
```

The tests can pass and the change can still fail the contract.

## ChatGPT skill

The reusable skill lives in [`skills/code-vouch`](skills/code-vouch). It teaches ChatGPT to:

1. build a change contract before judging the patch;
2. separate confirmed requirements from repository conventions and assumptions;
3. collect deterministic evidence first;
4. verify every behavior and invariant independently;
5. detect scope creep, dependency drift, and test weakening;
6. return `PASS`, `FAIL`, or `UNCERTAIN` without inventing certainty.

Example prompts:

```text
Use CodeVouch to verify this Claude Code patch against PAY-184.
```

```text
Create a CodeVouch contract before Cursor implements this feature.
```

```text
Review this PR and tell me what is proven versus merely claimed.
```

A packaged `skill.zip` can be uploaded to ChatGPT Skills. The source remains in this repository so the workflow is inspectable and versioned.

## Test it locally

Run the unit and integration tests:

```bash
make test
```

Run linting:

```bash
make lint
```

Run the three-scenario demo:

```bash
make demo
```

The demo exercises:

- **PASS:** targeted direct evidence passes and the patch remains inside scope;
- **FAIL:** tests pass, but the patch changes an out-of-scope file;
- **UNCERTAIN:** the contract has a confirmed requirement, but checks were not executed.

See [docs/testing.md](docs/testing.md) for a practical evaluation plan using your own agent-generated pull requests.

## What CodeVouch checks today

- changed, deleted, and renamed files;
- additions and deletions;
- allowed and forbidden path rules;
- maximum changed-file limits;
- direct dependency additions in common manifests;
- deleted test files;
- removed assertion signals;
- required test, type, lint, and security commands;
- direct evidence mapping to confirmed behaviors and invariants;
- unresolved questions that should block a confident PASS.

## What CodeVouch does not claim yet

- It does not formally prove arbitrary application behavior.
- It does not reliably identify whether code was written by AI.
- It does not automatically know whether a test truly proves a requirement.
- It does not replace code review, threat modeling, or production monitoring.
- It is not ready to act as a production merge gate without team-specific validation.

## Architecture

CodeVouch separates four concerns:

1. **Contract** — what should change, what must remain unchanged, and what evidence is required.
2. **Collector** — deterministic Git, dependency, test-integrity, and command evidence.
3. **Verifier** — maps direct evidence to each requirement and assigns a verdict.
4. **Integrations** — CLI today; ChatGPT skill today; GitHub checks and coding-agent hooks next.

See [docs/architecture.md](docs/architecture.md).

## Roadmap

- JSON Schema enforcement
- API and database-schema compatibility checks
- Claude Code completion hook
- Codex and Cursor workflow examples
- GitHub Action and Check Run annotations
- MCP server
- benchmark of agent-authored PRs that already pass CI
- false-positive and reviewer-usefulness measurement

See [docs/roadmap.md](docs/roadmap.md).

## Project status

CodeVouch is a pre-alpha open-source experiment.

The project should earn trust through reproducible evidence, realistic test cases, and measured false-positive rates—not broad claims about AI code quality.

The central question is:

> Can explicit change contracts catch meaningful mistakes that existing CI and generic AI review miss?

## Contributing

Contributions are especially welcome around:

- contract design;
- language-specific evidence collectors;
- test-integrity analysis;
- GitHub and coding-agent integrations;
- evaluation datasets;
- false-positive reduction.

Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

## Security

Contracts can contain commands. Inspect them before execution and use an isolated environment for untrusted repositories. See [SECURITY.md](SECURITY.md).

## License

Apache-2.0
