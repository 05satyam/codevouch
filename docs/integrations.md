# CodeVouch Integrations

CodeVouch is a lightweight contract-and-evidence verifier. Use it to block a merge when a change has not proven its confirmed requirements, has crossed declared scope, or has weakened the verification contract.

## Codex

Use the bundled skill source in `skills/code-vouch`.

### Local use

Ask Codex to use the local skill instructions:

```text
Use the CodeVouch skill in skills/code-vouch to verify this change against codevouch.json.
Run deterministic evidence first and return PASS, FAIL, or UNCERTAIN.
```

For a local repository, Codex should run:

```bash
python skills/code-vouch/scripts/collect_evidence.py \
  --repo . \
  --base origin/main \
  --head HEAD \
  --contract codevouch.json \
  --run-checks \
  --ci \
  --output codevouch-report.json
```

When a trusted baseline contract exists:

```bash
python skills/code-vouch/scripts/collect_evidence.py \
  --repo . \
  --base origin/main \
  --head HEAD \
  --contract codevouch.json \
  --baseline-contract main-codevouch.json \
  --run-checks \
  --ci \
  --output codevouch-report.json
```

### Installing as a Codex skill

Copy `skills/code-vouch` into your Codex skills directory, or package that directory according to your Codex skill workflow. The important files are:

- `SKILL.md`
- `references/change-contract.md`
- `references/vouch-report.md`
- `scripts/collect_evidence.py`
- `scripts/collector.py`
- `scripts/contract.py`

The skill should be used for verification of a specific change. It should not be used as a general style-review prompt.

## Cursor

This repository includes a Cursor rule at `.cursor/rules/codevouch.mdc`.

Use prompts like:

```text
Use the CodeVouch rule to create or update codevouch.json for this task.
Then verify the diff against origin/main and explain what is proven, violated, or unverified.
```

```text
Before I open this PR, run CodeVouch as a gate and give me the Markdown summary.
```

Recommended local command:

```bash
codevouch verify \
  --repo . \
  --base origin/main \
  --head HEAD \
  --contract codevouch.json \
  --run-checks \
  --ci \
  --markdown
```

If `codevouch` is not installed, use:

```bash
PYTHONPATH=src python -m codevouch verify \
  --repo . \
  --base origin/main \
  --head HEAD \
  --contract codevouch.json \
  --run-checks \
  --ci \
  --markdown
```

## GitHub Actions

Use CodeVouch as a normal CI step.

```yaml
name: CodeVouch

on:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install CodeVouch
        run: python -m pip install -e ".[dev]"
      - name: Verify contract evidence
        run: |
          codevouch verify \
            --repo . \
            --base origin/${{ github.base_ref }} \
            --head HEAD \
            --contract codevouch.json \
            --run-checks \
            --ci \
            --markdown
```

For contract weakening protection, keep a trusted baseline contract on the base branch and pass it with `--baseline-contract`.

```yaml
      - name: Save base contract
        run: |
          git show origin/${{ github.base_ref }}:codevouch.json > /tmp/base-codevouch.json
      - name: Verify contract evidence
        run: |
          codevouch verify \
            --repo . \
            --base origin/${{ github.base_ref }} \
            --head HEAD \
            --contract codevouch.json \
            --baseline-contract /tmp/base-codevouch.json \
            --run-checks \
            --ci \
            --markdown
```

## Gate Policy

Use conservative defaults for protected branches:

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

Start with advisory mode only if the team is still tuning contracts:

```json
{
  "gate": {
    "block_on_fail": true,
    "block_on_uncertain": false,
    "require_contract": true,
    "require_run_checks": true,
    "allowed_commands": ["pytest", "ruff"]
  }
}
```

Advisory mode should be temporary. A production gate is valuable only when missing evidence blocks merge.
