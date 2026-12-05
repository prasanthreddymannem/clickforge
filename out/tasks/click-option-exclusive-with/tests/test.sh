#!/bin/bash
# Verifier for a clickforge task. Runs inside the task container from /app.
mkdir -p /logs/verifier
cd /app
# Install the hidden feature tests (the agent never sees them).
cp /tests/test_forge_exclusive.py /app/tests/test_forge_exclusive.py
python -m pytest -p no:cacheprovider -q -o junit_family=xunit2 \
  --junitxml=/logs/verifier/junit.xml tests > /logs/verifier/pytest.log 2>&1
python /tests/compute_reward.py /logs/verifier/junit.xml \
  /tests/fail_to_pass.json /tests/pass_to_pass.json > /logs/verifier/reward.txt \
  || echo 0 > /logs/verifier/reward.txt
cat /logs/verifier/reward.txt
