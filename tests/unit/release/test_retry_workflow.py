"""The retry workflow may only repeat jobs that never got a machine, never a job that ran and failed."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TEXT = (ROOT / ".github" / "workflows" / "retry-no-runner.yml").read_text(encoding="utf-8")


def test_retries_are_capped_and_only_for_jobs_without_a_runner():
    assert "run_attempt < 9" in TEXT
    guard, rerun = TEXT.index("not acquired by Runner\" <<<"), TEXT.index("gh run rerun")
    assert guard < TEXT.index("exit 0", guard) < rerun


def test_it_follows_ci_and_never_checks_out_pull_request_code():
    assert "workflows: [ci]" in TEXT and "actions/checkout" not in TEXT and "contents: write" not in TEXT
