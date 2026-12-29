"""Publication must fail closed on partial, mixed, or unsafe exports."""
import unittest
from datetime import datetime, timezone
from scripts.snapshot import validate


def snapshot():
    repo = {"id": "r", "full_name": "demo/tool", "url": "https://github.com/demo/tool", "issue_count": 1}
    issue = {
        "id": "i", "repo_id": "r", "number": 1, "url": repo["url"] + "/issues/1",
        "complete": True, "status": "recommended",
        "checks": [{"key": key, "state": "clear"} for key in ("comments", "assignee", "pr")],
    }
    bid = "a" * 32
    return {
        "metadata": {
            "schema_version": 2, "ttl_hours": 36, "batch_id": bid, "issue_count": 1, "repository_count": 1,
            "counts": {"recommended": 1}, "successful_repos": 1, "checked_count": 1,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        },
        "issues": {"batch_id": bid, "items": [issue]},
        "repositories": {"batch_id": bid, "items": [repo]},
    }


class ReleaseGate(unittest.TestCase):
    def test_recovery_accepts_small_consistent_batch_but_cannot_publish_it(self):
        data = snapshot()
        self.assertIs(validate(data), data)
        with self.assertRaises(ValueError):
            validate(data, publishing=True)

    def test_mixed_or_unsafe_data_fails_closed(self):
        for field, value in [
            ("complete", False), ("url", "https://example.org"), ("excerpt", "Contact: user@example.invalid"),
            ("body", "full text"), ("comments", ["not public"]),
        ]:
            data = snapshot()
            data["issues"]["items"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate(data)
        data = snapshot()
        data["issues"]["batch_id"] = "b" * 32
        with self.assertRaises(ValueError):
            validate(data)
