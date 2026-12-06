"""Run the tests once and write the reward.

Reward: if any pass_to_pass test does not pass -> 0.0; else passed fail_to_pass / all fail_to_pass.
"""
import json
import os
import subprocess
import sys

OUT = "/logs/verifier"
outcome_file = os.path.join(OUT, "outcomes.json")
env = dict(os.environ, OUTCOME_FILE=outcome_file, PYTHONPATH="/tests")
cmd = [sys.executable, "-m", "pytest", "-m", "not stress", "-p", "outcome_plugin",
       "-p", "no:cacheprovider", "-q", "-rfE", "tests"]
with open(os.path.join(OUT, "pytest_output.txt"), "w") as log:
    subprocess.run(cmd, cwd="/app", env=env, stdout=log, stderr=subprocess.STDOUT)

outcomes = json.load(open(outcome_file)) if os.path.exists(outcome_file) else {}
f2p = json.load(open("/tests/fail_to_pass.json"))
p2p = json.load(open("/tests/pass_to_pass.json"))

p2p_failed = [t for t in p2p if outcomes.get(t) != "passed"]
f2p_passed = [t for t in f2p if outcomes.get(t) == "passed"]
f2p_failed = [t for t in f2p if outcomes.get(t) != "passed"]
reward = 0.0 if p2p_failed else (len(f2p_passed) / len(f2p) if f2p else 0.0)

with open(os.path.join(OUT, "reward.txt"), "w") as f:
    f.write(str(reward))
with open(os.path.join(OUT, "grading.json"), "w") as f:
    json.dump({"reward": reward,
               "fail_to_pass": {"total": len(f2p), "passed": len(f2p_passed), "failed": f2p_failed},
               "pass_to_pass": {"total": len(p2p), "failed": p2p_failed[:50], "failed_count": len(p2p_failed)}},
              f, indent=2)
print(f"reward={reward} f2p {len(f2p_passed)}/{len(f2p)} p2p_failed={len(p2p_failed)}/{len(p2p)}")
