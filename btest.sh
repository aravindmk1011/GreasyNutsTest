#!/usr/bin/env bash
# Run the integration test suite and generate an HTML report
set -e
pytest "$@" --html=report.html --self-contained-html -m integration
echo "Test run complete. Report saved to report.html"
