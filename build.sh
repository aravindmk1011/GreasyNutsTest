#!/usr/bin/env bash
# build.sh — Create venv and install GreasyNutsTest dependencies
# Usage: ./build.sh
# Exit 0 on success, 1 on failure

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${SCRIPT_DIR}/.venv"

print_header() {
    echo ""
    echo "================================================================"
    echo "  $1"
    echo "================================================================"
}

print_ok()   { echo "  [OK]  $1"; }
print_fail() { echo "  [FAIL] $1"; exit 1; }

# ── Step 1: venv ────────────────────────────────────────────────────────────
print_header "STEP 1 — Virtual Environment"

if [ ! -d "${VENV_DIR}" ]; then
    echo "  Creating .venv at ${VENV_DIR}"
    python3 -m venv "${VENV_DIR}"
    print_ok ".venv created"
else
    print_ok ".venv already exists"
fi

PIP="${VENV_DIR}/bin/pip"

# ── Step 2: upgrade pip ─────────────────────────────────────────────────────
print_header "STEP 2 — Upgrade pip"
"${PIP}" install --upgrade pip --quiet && print_ok "pip upgraded"

# ── Step 3: install dependencies ────────────────────────────────────────────
print_header "STEP 3 — Install dependencies"
"${PIP}" install -r "${SCRIPT_DIR}/requirements.txt" --quiet \
    && print_ok "requirements.txt installed" \
    || print_fail "requirements.txt install failed"

print_header "BUILD RESULT"
echo "  SUCCESS — run ./btest.sh to execute integration tests"
echo "  (Ensure the GreasyNuts API is running on http://127.0.0.1:5000)"
echo ""
