#!/usr/bin/env bash
# btest.sh — Run GreasyNuts ERP integration tests with HTML report
# Usage: ./btest.sh
# Requires: ./build.sh to have been run first
#           GreasyNuts API running on http://127.0.0.1:5000

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${SCRIPT_DIR}/.venv"
PYTEST="${VENV_DIR}/bin/pytest"

print_header() {
    echo ""
    echo "================================================================"
    echo "  $1"
    echo "================================================================"
}

# ── Preflight ───────────────────────────────────────────────────────────────
print_header "PREFLIGHT"

if [ ! -f "${PYTEST}" ]; then
    echo "  [ERROR] pytest not found — run ./build.sh first"
    exit 1
fi

echo "  Python : $("${VENV_DIR}/bin/python" --version)"
echo "  pytest : $("${PYTEST}" --version 2>&1)"
echo "  target : ${SCRIPT_DIR}/tests"
echo "  report : ${SCRIPT_DIR}/report.html"

# ── Run tests ───────────────────────────────────────────────────────────────
print_header "RUNNING INTEGRATION TESTS"

source "${VENV_DIR}/bin/activate"
set +e

"${PYTEST}" \
    tests/ \
    -v \
    --tb=short \
    -m integration \
    --html="${SCRIPT_DIR}/report.html" \
    --self-contained-html \
    "$@" \
    2>&1

PYTEST_EXIT=$?
set -e

# ── Summary ─────────────────────────────────────────────────────────────────
print_header "SUMMARY"

if [ "${PYTEST_EXIT}" -eq 0 ]; then
    echo "  RESULT : ALL TESTS PASSED"
else
    echo "  RESULT : SOME TESTS FAILED (exit code: ${PYTEST_EXIT})"
fi

echo "  Report : ${SCRIPT_DIR}/report.html"
echo ""

exit "${PYTEST_EXIT}"
