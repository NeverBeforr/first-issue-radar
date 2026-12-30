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
    def test_new_fields_and_public_timeline_only_allow_reviewed_values(self):
        data = snapshot()
        row = data["issues"]["items"][0]
        event = {"type": "inquiry", "at": "2026-12-12T10:00:00Z", "url": row["url"] + "#issuecomment-91"}
        row.update(work_type="docs", template_key="docs-012345abcdef", events=[event])
        self.assertIs(validate(data), data)
        for patch in (
            {"body": "private comment"}, {"login": "private author"}, {"type": "unapproved"},
            {"at": "2026-02-30T10:00:00Z"}, {"at": "2026-12-12"}, {"at": None},
            {"url": "https://example.org/demo/tool/pull/1"},
            {"url": "https://github.com/demo/tool/issues/2#issuecomment-91"},
            {"url": "https://github.com/demo/tool/pull/1?login=redacted"},
            {"url": "https://github.com/demo/../pull/2"},
        ):
            row["events"] = [dict(event, **patch)]
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                validate(data)
        row["events"] = []
        for fields in (dict(template_key="docs-free-text"), dict(work_type="private"),
                       dict(events=[event] * 9), dict(events={}), dict(events=["text"])):
            data = snapshot()
            data["issues"]["items"][0].update(fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                validate(data)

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
        data["issues"]["items"][0]["checks"][0]["detail"] = {"body": "not public"}
        with self.assertRaises(ValueError):
            validate(data)
        data = snapshot()
        data["issues"]["batch_id"] = "b" * 32
        with self.assertRaises(ValueError):
            validate(data)
