#!/bin/bash
# Verifier: put the hidden feature tests in click's test folder, run click's suite once
# (stress tests excluded, click's own pytest settings apply), and write the reward.
cd /app
mkdir -p /logs/verifier
cp /tests/test_feature.py /app/tests/test_feature.py
python /tests/grade.py || echo 0 > /logs/verifier/reward.txt
