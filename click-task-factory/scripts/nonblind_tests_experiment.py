"""Experiment: blind vs NON-blind test agent (PAID: one tests-stage LLM call per candidate, plus repairs).

Non-blind = the same test agent, prompt and checks, but the spec text is followed by the reference solution.patch.
Output goes to <out_root>/candidates/<id>/ (never into the real candidates/), with a copy of click/src at
<out_root>/click/src, so scripts/oracle_precheck.py and scripts/mutation_check.py can run on it unchanged.

Usage (from the project root): python scripts/nonblind_tests_experiment.py <out_root> [ids...]
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from factory.stages import tests_agent  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

try:  # same as factory/run.py: keys and caps come from .env
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass


def main() -> None:
    out_root = Path(sys.argv[1]).resolve()
    ids = sys.argv[2:] or sorted(p.name for p in (ROOT / "candidates").iterdir() if p.is_dir())
    if not (out_root / "click" / "src").is_dir():
        shutil.copytree(ROOT / "click" / "src", out_root / "click" / "src")
    repo_map = json.loads((ROOT / "repo_map.json").read_text(encoding="utf-8"))
    for tid in ids:
        src = ROOT / "candidates" / tid
        dst = out_root / "candidates" / tid
        (dst / "solution").mkdir(parents=True, exist_ok=True)
        patch = (src / "solution" / "solution.patch").read_text(encoding="utf-8")
        shutil.copy(src / "solution" / "solution.patch", dst / "solution" / "solution.patch")
        spec = (src / "instruction.md").read_text(encoding="utf-8")
        spec_plus = (spec.rstrip() + "\n\n# Reference solution (NON-BLIND EXPERIMENT: you may read it)\n\n"
                     "This unified diff is the reference implementation of the specification above.\n\n"
                     "```diff\n" + patch.rstrip() + "\n```\n")
        res = tests_agent.write_tests(tid, spec_plus, repo_map, repo=ROOT / "click")
        tests_agent.write_files(res, dst, force=True)
        print(f"{tid:34} passed={res.passed} attempts={res.attempts} tests={len(res.test_names)} "
              f"f2p={len(res.fail_to_pass)}", flush=True)


if __name__ == "__main__":
    main()
