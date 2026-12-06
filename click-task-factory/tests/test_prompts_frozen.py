"""Prompt files are part of every cache key: changing even one byte (an editor adding blank lines at the top did
this on 2026-12-02/03) makes replay miss. Old versions are frozen; a change must be a new prompts/<name>_vN.md.

If you add a NEW prompt version, add its hash here. Never update the hash of an existing one."""

import hashlib
from pathlib import Path

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"

FROZEN = {
    "ideator_v1.md": "61d06b68e4ec658715a10db16b87889f5364ec6bc9dab7aeb25f14f5eceb32df",
    "reader_v1.md": "42fe66cc47b53ee5649cce2a98c09eda236ef567db071a30a82004b6a3a4471a",
    "solution_v1.md": "69c7a8a6c34c62e5ff587c0f7f2950f454e47b15438c6ade8303dccb2cf42559",
    "spec_arbiter_v1.md": "18038acb114e7b4f6709470ed4869a617829ad4e0bb5696567c5a0c987079948",
    "spec_review_v1.md": "c45757526b0b3bd5c326aa2be5ef0ae672ad4afd202515d2c605c5f4b927a34a",
    "spec_v1.md": "a693206ef126dc8ae41c4099e425d14fab16143b76750c2a9fa394c5d001e3f2",
    "spec_v2.md": "53a9c68952577c39500a4c0f3f40b8380bbe815a9bb519047069081022372d32",
    "system_v1.md": "a98db66e61ecf576861e8b2e04e41eebd0983530abb7895e3bf999d29c776d15",
    "tests_v1.md": "c737b97d190bc65b352615674032dea6d436046eb5ee23ab61dcc01bdcc19e3a",
}


def test_frozen_prompts_are_unchanged():
    changed = [n for n, h in FROZEN.items() if hashlib.sha256((PROMPTS / n).read_bytes()).hexdigest() != h]
    assert not changed, f"frozen prompt files changed (breaks replay; make a new _vN instead): {changed}"


def test_every_prompt_file_is_frozen():
    assert sorted(p.name for p in PROMPTS.glob("*.md")) == sorted(FROZEN)
