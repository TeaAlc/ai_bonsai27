#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
python3 -B tests/test-reasoning-benchmark.py
python3 -B tests/test-llm-engine-reference.py
python3 -B tests/test-reasoning-suite.py
python3 -B tests/test-synthetic-reasoning-suite.py
python3 -B tests/test-synthetic-reasoning-benchmark.py
python3 -B tests/test-strategic-reasoning.py
python3 -B tests/test-reasoning-variants.py
python3 -B tests/test-reasoning-experiments.py
python3 -B tests/test-reasoning-profiles.py
python3 -B tests/test-reasoning-continuation.py
python3 -B tests/test-reasoning-controllers.py
python3 -B tests/test-reasoning-sampling.py
python3 -B tests/test-reasoning-native.py
python3 -B tests/test-reasoning-code-exit.py
python3 -B tests/test-reasoning-planning.py
python3 -B tests/test-reasoning-room.py
python3 -B tests/test-reasoning-fallback.py
python3 -B tests/test-reasoning-boundary-grace.py
python3 -B tests/test-reasoning-statistics.py
python3 -B tests/test-reasoning-language.py
python3 -B tests/test-exact-calculator.py
python3 -B tests/test-calculator-assist.py
python3 -B tests/test-python-assist.py
python3 -B tests/test-python-terminal.py
python3 -B tests/test-reasoning-skills.py
python3 -B tests/test-text-compute.py
python3 -B tests/test-text-warmups.py
python3 -B tests/test-json-compute.py
python3 -B tests/test-trace-diagnostics.py
python3 -B tests/test-rank-entropy-runtime.py
python3 -B tests/test-synthetic-report.py
python3 -B tests/test-control-vector-pilot.py
python3 -B tests/test-router-feasibility.py
python3 -B tests/test-path-judge.py
python3 -B tests/test-path-judge-measurement.py
python3 -B tests/test-reasoning-geometry.py
python3 -B tests/test-reasoning-leaderboard.py
python3 -B tests/test-reasoning-event-exit.py
python3 -B tests/test-reasoning-stream.py
python3 -B tests/test-reasoning-confidence.py
python3 -B tests/test-confidence-analysis.py
python3 -B tests/test-reasoning-diagnostics.py
python3 -B tests/test-compare-reasoning-runs.py
python3 -B tests/test-reasoning-code-examples.py
python3 -B tests/test-bounded-coding-runner.py
python3 -B tests/test-reasoning-judge.py
python3 -B tests/test-reasoning-success-probe.py
python3 -B tests/test-reasoning-repair.py
python3 -B tests/test-reasoning-trace.py
python3 -B tests/test-backend-patches.py
# Fixtures never publish images or modify this checkout's Git refs.
for test in test-logging test-version test-create-release test-release-tag test-model-download test-gpu-backend test-cuda-probe test-settings test-simple-request test-run-image; do
    bash "tests/$test.sh"
done
for test in test-image-benchmark test-image-formats test-image-service test-image-clients test-image-supervisor test-image-download test-image-push test-registry test-published-release test-download-signals test-backend-prepare test-ada-source test-blackwell-source test-build-snapshot test-qa-evidence test-api-support test-api-http test-text-benchmark test-gpu-memory-summary test-nvidia-setup test-config test-benchmark-evidence test-native-build test-ada-reasoning-profile test-compare-benchmarks test-package-backend test-runtime-deduplication test-benchmark-worker; do
    python3 -B "tests/$test.py"
done
