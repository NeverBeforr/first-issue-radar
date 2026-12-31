"""Offline checks for the scheduled and manual public snapshot workflow."""
from pathlib import Path
import json
from datetime import datetime, timedelta, timezone
import unittest

from scripts import refresh_gate


WORKFLOW = (Path(__file__).resolve().parents[1] / ".github/workflows/refresh.yml").read_text(encoding="utf8")


class RefreshWorkflow(unittest.TestCase):
    def test_full_refresh_runs_hourly_and_on_demand(self):
        self.assertIn("  workflow_dispatch:", WORKFLOW)
        self.assertNotIn("  schedule:", WORKFLOW)
        self.assertNotIn("- cron:", WORKFLOW)
        config = json.loads((Path(__file__).resolve().parents[1] / "scheduler/wrangler.jsonc").read_text())
        self.assertEqual(config["triggers"]["crons"], ["15,25,35 * * * *"])
        self.assertFalse(config["workers_dev"])
        self.assertFalse(config["preview_urls"])
        self.assertIn("  cancel-in-progress: false", WORKFLOW)
        self.assertIn("  group: daily-data", WORKFLOW)

    def test_only_validated_snapshots_reach_the_data_branch(self):
        collect, publish = WORKFLOW.split("\n  publish:\n")
        self.assertIn("permissions:\n  contents: read", collect)
        self.assertNotIn("contents: write", collect)
        steps = [
            "python scripts/snapshot.py restore previous.json",
            "run: python scripts/refresh_gate.py",
            "run: python -m collector\n",
            "run: python scripts/snapshot.py pack snapshot.json",
            "uses: actions/upload-artifact@",
        ]
        positions = [collect.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(collect.count("if: steps.window.outputs.collect == 'true'"), 3)
        self.assertIn("collect: ${{ steps.window.outputs.collect }}", collect)
        self.assertIn("needs: collect", publish)
        self.assertIn("if: needs.collect.outputs.collect == 'true'", publish)
        self.assertIn("git push origin HEAD:refs/heads/pulse-data", publish)
        self.assertIn("$(date -u +%FT%H:%MZ)", publish)


class RefreshGate(unittest.TestCase):
    def test_slots_use_the_previous_quarter_past_even_at_midnight(self):
        start = datetime(2026, 12, 31, 0, 15, tzinfo=timezone.utc)
        old = {"generated_at": (start - timedelta(seconds=1)).isoformat()}
        fresh = {"generated_at": start.isoformat()}
        self.assertTrue(refresh_gate.due(old, start))
        self.assertFalse(refresh_gate.due(fresh, start))
        self.assertFalse(refresh_gate.due(fresh, start + timedelta(minutes=59, seconds=59)))
        self.assertTrue(refresh_gate.due(fresh, start + timedelta(hours=1)))
        self.assertFalse(refresh_gate.due(old, start - timedelta(seconds=1)))
        local = start.astimezone(timezone(timedelta(hours=8)))
        self.assertFalse(refresh_gate.due(fresh, local + timedelta(minutes=10)))

    def test_invalid_clock_does_not_bypass_guard(self):
        now = datetime(2026, 12, 31, tzinfo=timezone.utc)
        for timestamp in ["bad", "2026-12-31", (now + timedelta(minutes=6)).isoformat()]:
            with self.subTest(timestamp=timestamp), self.assertRaises(ValueError):
                refresh_gate.due({"generated_at":timestamp}, now)
