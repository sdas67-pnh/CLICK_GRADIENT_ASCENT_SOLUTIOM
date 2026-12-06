"""pytest plugin: record the outcome of every test (by node id) to $OUTCOME_FILE."""
import json
import os

_outcomes = {}


def pytest_runtest_logreport(report):
    nid = report.nodeid
    if report.when == "call":
        if hasattr(report, "wasxfail"):
            _outcomes[nid] = "xfailed" if report.skipped else "xpassed"
        else:
            _outcomes[nid] = report.outcome
    elif report.failed:  # setup/teardown error
        _outcomes[nid] = "error"
    elif report.skipped and nid not in _outcomes:
        _outcomes[nid] = "skipped"


def pytest_sessionfinish(session, exitstatus):
    with open(os.environ["OUTCOME_FILE"], "w") as f:
        json.dump(_outcomes, f, indent=0, sort_keys=True)
