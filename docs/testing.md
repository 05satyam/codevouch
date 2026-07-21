# Testing CodeVouch

The most useful tests are not toy syntax errors. Evaluate CodeVouch on patches that already compile and pass ordinary CI.

## Fast local checks

```bash
python -m pip install -e ".[dev]"
pytest -q
ruff check src tests
bash examples/demo/run_demo.sh
```

## Three required scenarios

### PASS

Use a narrow patch with targeted tests directly mapped to every confirmed requirement. Keep the change within scope and leave no unresolved questions.

Expected result: `PASS`.

### FAIL

Make the targeted tests pass, then introduce one of these:

- edit a forbidden path;
- add a new direct dependency while dependencies are disallowed;
- delete a test;
- fail a required command;
- exceed the maximum file limit.

Expected result: `FAIL` with reproducible evidence.

### UNCERTAIN

Do one of these:

- omit `--run-checks`;
- leave a confirmed requirement without direct mapped evidence;
- use only indirect broad regression tests;
- leave a material unresolved question.

Expected result: `UNCERTAIN`.

## Real-world evaluation

Collect 20 to 50 human- or agent-authored pull requests. Prefer changes that pass existing CI.

For each change, record:

1. the original task or issue;
2. a manually reviewed change contract;
3. ordinary CI and reviewer findings;
4. CodeVouch findings;
5. whether the repository owner considered each finding useful;
6. false positives;
7. contract-authoring time;
8. whether CodeVouch changed the merge decision.

## Continue criteria

Continue investing when:

- CodeVouch repeatedly catches meaningful contract or scope violations missed by ordinary CI;
- reviewers consider at least half of unique findings useful;
- false-positive rates remain low enough that teams keep the check enabled;
- contract creation becomes faster with templates or issue extraction.

## Pivot or stop criteria

Reconsider the approach when:

- most findings duplicate existing lint, tests, or security scanners;
- developers refuse to review or maintain the contract;
- evidence mappings are routinely overstated;
- blocking false positives are common;
- the system adds more review time than value.
