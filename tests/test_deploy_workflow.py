"""Deploys must never overlap: two Terraform applies at once raced on 12-28 (#15/#16)."""
from pathlib import Path

WF = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "deploy.yml").read_text()


def test_deploys_run_one_at_a_time_and_finish():
    assert "\nconcurrency:\n  group: deploy-master\n  cancel-in-progress: false\n" in WF


def test_contact_logs_are_kept_90_days():
    tf = (Path(__file__).resolve().parents[1] / "infra" / "contact-form.tf").read_text()
    block = tf.split('resource "aws_cloudwatch_log_group" "contact_handler"')[1].split("}")[0]
    assert "retention_in_days = 90" in block
