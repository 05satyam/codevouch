# Architecture

CodeVouch separates verification into four layers.

## 1. Change contract

The contract records:

- task intent and source;
- expected observable behaviors;
- protected invariants;
- allowed and forbidden paths;
- dependency and test-integrity policies;
- required commands;
- explicit evidence-to-requirement mappings;
- unresolved questions.

Every rule has an authority level. Confirmed requirements affect the merge verdict. Repository-derived and inferred rules remain visible but are not silently promoted.

## 2. Evidence collector

The collector does not use an LLM. It reads Git state and can execute reviewed commands. It currently gathers:

- file and line changes;
- scope violations;
- direct dependency additions and removals;
- deleted tests and removed assertion signals;
- test, type, lint, and security command results.

## 3. Verifier

The verifier marks each requirement:

- `verified`;
- `violated`;
- `unverified`;
- `not_applicable` in the ChatGPT workflow.

A command can verify a requirement only when the contract explicitly maps it with `covers` and sets `direct: true`.

## 4. Integrations

The same model can be exposed through:

- the local CLI;
- a lightweight CI gate using `--ci`;
- the ChatGPT skill;
- coding-agent completion hooks;
- a GitHub Action or Check Run;
- an MCP server.

## Gate layer

The gate layer is intentionally narrower than correctness proof. It decides whether a verified report is merge-blocking according to explicit policy:

- block `FAIL`;
- block `UNCERTAIN`;
- require a contract;
- require evidence execution;
- restrict evidence commands to an allowlist;
- block contract weakening when a trusted baseline contract is supplied.

This keeps the production use case auditable: a merge is allowed only when required evidence actually ran, mapped directly to confirmed requirements, and no declared policy was violated.

## Trust boundary

Deterministic evidence has priority over model reasoning. A model may propose tests, identify suspicious changes, or explain results, but it must not convert an unexecuted claim into a verified result.

## Verdicts

- **PASS:** every confirmed behavior and invariant has credible direct evidence, all required checks pass, and no explicit policy is violated.
- **FAIL:** a confirmed requirement, required check, or explicit policy is violated.
- **UNCERTAIN:** no failure is proven, but material evidence or requirements remain incomplete.
