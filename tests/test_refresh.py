"""Offline checks for the scheduled and manual public snapshot workflow."""
from pathlib import Path
import re
import unittest


WORKFLOW = (Path(__file__).resolve().parents[1] / ".github/workflows/refresh.yml").read_text(encoding="utf8")


class RefreshWorkflow(unittest.TestCase):
    def test_full_refresh_runs_hourly_and_on_demand(self):
        self.assertIn("  workflow_dispatch:", WORKFLOW)
        self.assertIn("  schedule:", WORKFLOW)
        schedules = re.findall(r"(?m)^ +- cron: (.+)$", WORKFLOW)
        self.assertEqual([value.strip("'\"") for value in schedules], ["15 * * * *"])
        self.assertIn("  cancel-in-progress: false", WORKFLOW)
        self.assertIn("  group: daily-data", WORKFLOW)

    def test_only_validated_snapshots_reach_the_data_branch(self):
        collect, publish = WORKFLOW.split("\n  publish:\n")
        self.assertIn("permissions:\n  contents: read", collect)
        self.assertNotIn("contents: write", collect)
        steps = [
            "python scripts/snapshot.py restore previous.json",
            "run: python -m collector\n",
            "run: python scripts/snapshot.py pack snapshot.json",
            "uses: actions/upload-artifact@",
        ]
        positions = [collect.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("needs: collect", publish)
        self.assertIn("git push origin HEAD:refs/heads/pulse-data", publish)
        self.assertIn("$(date -u +%FT%H:%MZ)", publish)
