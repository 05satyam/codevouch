#!/usr/bin/env bash
set -u

PROJECT_ROOT=$(cd "$(dirname "$0")/../.." && pwd)
PYTHON_BIN=${PYTHON:-python3}
export PYTHONPATH="$PROJECT_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
WORKDIR=$(mktemp -d)
trap 'rm -rf "$WORKDIR"' EXIT

make_repo() {
  local repo=$1
  mkdir -p "$repo/src" "$repo/tests"
  git -C "$repo" init -q
  git -C "$repo" config user.email demo@codevouch.local
  git -C "$repo" config user.name "CodeVouch Demo"
  touch "$repo/src/__init__.py"
  cat > "$repo/src/service.py" <<'PY'
def transform(value):
    return value + 1
PY
  cat > "$repo/tests/test_service.py" <<'PY'
from src.service import transform


def test_transform():
    assert transform(1) == 2
PY
  git -C "$repo" add .
  git -C "$repo" commit -qm base
}

write_contract() {
  local contract_path=$1
  cat > "$contract_path" <<'JSON'
{
  "schema_version": "1.0",
  "task": {
    "id": "DEMO-1",
    "intent": "Increase the transform offset from one to two",
    "source": "Demo task"
  },
  "expected_behaviors": [
    {
      "id": "B1",
      "statement": "transform(1) returns 3",
      "authority": {
        "level": "confirmed",
        "source": "Demo acceptance criterion"
      }
    }
  ],
  "invariants": [
    {
      "id": "I1",
      "statement": "transform(0) returns 2",
      "authority": {
        "level": "confirmed",
        "source": "Demo compatibility criterion"
      }
    }
  ],
  "scope": {
    "allowed_paths": ["src/**", "tests/**"],
    "forbidden_paths": [],
    "max_files_changed": 4,
    "allow_new_dependencies": false
  },
  "policies": {
    "forbid_test_deletion": true,
    "forbid_assertion_removal": false
  },
  "required_evidence": [
    {
      "id": "E1",
      "name": "targeted behavior checks",
      "command": [
        "python3",
        "-c",
        "from src.service import transform; assert transform(1) == 3; assert transform(0) == 2"
      ],
      "covers": ["B1", "I1"],
      "direct": true,
      "required": true
    }
  ],
  "unresolved_questions": []
}
JSON
}

run_case() {
  local expected=$1
  shift
  set +e
  output=$("$PYTHON_BIN" -m codevouch "$@" 2>&1)
  status=$?
  set -e
  echo "$output"
  case "$expected" in
    PASS) expected_status=0 ;;
    FAIL) expected_status=1 ;;
    UNCERTAIN) expected_status=3 ;;
  esac
  if [[ $status -ne $expected_status ]]; then
    echo "Expected exit $expected_status for $expected, received $status" >&2
    exit 1
  fi
}

set -e

echo "=== PASS: direct evidence passes and scope is respected ==="
PASS_REPO="$WORKDIR/pass"
make_repo "$PASS_REPO"
PASS_CONTRACT="$WORKDIR/pass-codevouch.json"
write_contract "$PASS_CONTRACT"
cat > "$PASS_REPO/src/service.py" <<'PY'
def transform(value):
    return value + 2
PY
git -C "$PASS_REPO" add .
git -C "$PASS_REPO" commit -qm change
run_case PASS verify \
  --repo "$PASS_REPO" \
  --base HEAD~1 \
  --head HEAD \
  --contract "$PASS_CONTRACT" \
  --run-checks

echo
echo "=== FAIL: checks pass, but an out-of-scope file changed ==="
FAIL_REPO="$WORKDIR/fail"
make_repo "$FAIL_REPO"
FAIL_CONTRACT="$WORKDIR/fail-codevouch.json"
write_contract "$FAIL_CONTRACT"
cat > "$FAIL_REPO/src/service.py" <<'PY'
def transform(value):
    return value + 2
PY
mkdir -p "$FAIL_REPO/docs"
echo "unrelated change" > "$FAIL_REPO/docs/notes.md"
git -C "$FAIL_REPO" add .
git -C "$FAIL_REPO" commit -qm change
run_case FAIL verify \
  --repo "$FAIL_REPO" \
  --base HEAD~1 \
  --head HEAD \
  --contract "$FAIL_CONTRACT" \
  --run-checks

echo
echo "=== UNCERTAIN: direct checks were declared but not executed ==="
UNCERTAIN_REPO="$WORKDIR/uncertain"
make_repo "$UNCERTAIN_REPO"
UNCERTAIN_CONTRACT="$WORKDIR/uncertain-codevouch.json"
write_contract "$UNCERTAIN_CONTRACT"
cat > "$UNCERTAIN_REPO/src/service.py" <<'PY'
def transform(value):
    return value + 2
PY
git -C "$UNCERTAIN_REPO" add .
git -C "$UNCERTAIN_REPO" commit -qm change
run_case UNCERTAIN verify \
  --repo "$UNCERTAIN_REPO" \
  --base HEAD~1 \
  --head HEAD \
  --contract "$UNCERTAIN_CONTRACT"

echo
echo "CodeVouch demo completed successfully."
