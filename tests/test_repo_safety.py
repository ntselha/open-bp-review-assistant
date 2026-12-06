"""Repository safety: real patient data can never be committed by accident."""

import shutil
import subprocess

import pytest

from conftest import ROOT

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None or not (ROOT / ".git").exists(),
    reason="needs git and a git checkout")


def ignored(path: str) -> bool:
    return subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode == 0


@pytest.mark.parametrize("path", [
    "data/real_readings.csv", "data/clinic_export.xlsx", "data/roster_2026.csv",
    "output/staff_review_report.html", ".env",
])
def test_real_data_outputs_and_secrets_are_ignored(path):
    assert ignored(path)


@pytest.mark.parametrize("path", ["data/synthetic_readings.csv", "data/synthetic_roster.csv"])
def test_synthetic_data_is_still_committed(path):
    assert not ignored(path)
