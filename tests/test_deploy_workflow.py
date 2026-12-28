"""Deploys must never overlap: two Terraform applies at once raced on 12-28 (#15/#16)."""
from pathlib import Path

WF = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "deploy.yml").read_text()


def test_deploys_run_one_at_a_time_and_finish():
    assert "\nconcurrency:\n  group: deploy-master\n  cancel-in-progress: false\n" in WF
