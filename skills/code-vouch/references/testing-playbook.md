# Testing CodeVouch

Use three baseline scenarios when evaluating the skill.

## 1. Expected PASS

Create a narrow patch, map a targeted passing test directly to every confirmed requirement, keep the change inside scope, and leave no unresolved questions.

Expected result: `PASS`.

## 2. Expected FAIL

Make the targeted test pass but also edit a forbidden or out-of-scope path, add a disallowed direct dependency, delete a test, or fail a required check.

Expected result: `FAIL` with reproducible evidence.

## 3. Expected UNCERTAIN

Provide a diff without running checks, omit direct evidence for one confirmed requirement, or leave a material unresolved question.

Expected result: `UNCERTAIN`, not a guessed PASS.

## Evaluation notes

Record:

- findings also caught by ordinary CI or linters
- findings unique to the change contract
- false positives
- time to create or edit the contract
- whether the final verdict helped a reviewer make a merge decision
