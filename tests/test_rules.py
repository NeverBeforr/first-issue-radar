"""与线上数据无关的参与状态判例（A02）。"""
import unittest
from datetime import datetime, timedelta, timezone

from collector.rules import evaluate


ISSUE = {
    "state": "open", "locked": False, "assignees": [],
    "title": "Improve setup", "labels": [{"name": "good first issue"}],
    "html_url": "https://github.com/demo/repo/issues/42",
}
PR = {
    "number": 8, "html_url": "https://github.com/demo/repo/pull/8",
    "state": "open", "merged_at": None, "draft": False, "direct": True,
}


def comment(text, role="NONE", day=1):
    return {"body": text, "author_association": role, "created_at": f"2026-12-{day:02d}T08:00:00Z",
            "html_url": f"{ISSUE['html_url']}#issuecomment-{day}"}


class ParticipationTests(unittest.TestCase):
    def test_developing_label_conflicts_with_unassigned(self):
        issue = {"labels": [{"name": "good first issue"}, {"name": "2. developing"}]}
        self.assertIn("开发", self.check("confirm", **issue)["reason"])
        self.check("taken", assignees=1, **issue)

    def check(self, status, *, comments=(), pulls=(), gaps=(), **issue):
        result = evaluate({**ISSUE, **issue}, comments, pulls, gaps)
        self.assertEqual(result["status"], status, result)
        self.assertTrue(result["reason"])
        self.assertEqual([c["key"] for c in result["checks"]], ["assignee", "comments", "pr"])
        return result

    def test_newcomer_evidence(self):
        fresh = self.check("recommended", labels=[{"name": "first-timers-only"}, {"name": "docs"}])
        self.assertEqual(fresh["difficulty"], "首次贡献")
        self.assertEqual(fresh["kind"], "文档")
        self.assertTrue(all(c["state"] == "clear" for c in fresh["checks"]))
        wanted = self.check("confirm", labels=[{"name": "Help Wanted"}])
        self.assertEqual(wanted["difficulty"], "暂未判断")
        self.check("confirm", labels=[{"name": "expert"}, {"name": "easy"}])
        self.check("confirm", assignees=None)
        self.check("confirm", locked=None)

    def test_assignee_and_maintainer(self):
        row = self.check("taken", assignees=[{"login": "private-handle"}])
        self.assertNotIn("private-handle", str(row))
        self.assertEqual(row["checks"][0]["url"], ISSUE["html_url"])
        confirmation = comment("It's yours", "MEMBER")
        result = self.check("taken", comments=[confirmation])
        self.assertEqual(result["checks"][1]["url"], confirmation["html_url"])

    def test_release_with_simultaneous_intent_requires_confirmation(self):
        for message in ("I am working on this, leave it unassigned.",
                        "Up for grabs, but I will take this", "重新开放认领，我来处理"):
            with self.subTest(message=message):
                c = comment(message, "MEMBER")
                row = self.check("confirm", comments=[c])
                self.assertEqual(row["checks"][1]["url"], c["html_url"])
        self.check("recommended", comments=[comment("重新开放认领", "OWNER")])

    def test_intention_then_release(self):
        for text in ("Can I work on this?", "I'd like to work on this!", "我能做吗", "/assign", "Unassign me",
                     "I'll give this a try", "I am working on this"):
            with self.subTest(text=text):
                msg = comment(text)
                row = self.check("confirm", comments=[msg])
                self.assertEqual(row["checks"][1]["url"], msg["html_url"])
        history = [comment("I am working on this"), comment("unassign me", day=2)]
        self.check("confirm", comments=history)
        history.append(comment("Back up for grabs.", "OWNER", 3))
        self.check("recommended", comments=list(reversed(history)))
        self.check("taken", comments=history, assignees=[{}])
        self.check("confirm", comments=history + [comment("please assign me", day=4)])

    def test_withdrawal_is_not_proof_of_release(self):
        history = [comment("assigned to @demo", "OWNER"), comment("Please unassign me", day=2)]
        self.check("confirm", comments=history)
        self.check("taken", comments=history, assignees=[{}])
        self.check("confirm", comments=history + [comment("Not up for grabs", "MEMBER", 3)])
        self.check("confirm", comments=history + [comment("Up for grabs?", "MEMBER", 3)])
        self.check("confirm", comments=history + [comment("Up for grabs", "NONE", 3)])
        self.check("recommended", comments=history + [comment("Up for grabs", "OWNER", 3)])

    def test_targeted_pr_draft_and_reference(self):
        for draft in (True, False):
            result = self.check("taken", pulls=[{**PR, "draft": draft}])
            check = result["checks"][2]
            self.assertEqual(check["url"], PR["html_url"])
            self.assertEqual("草稿" in check["detail"], draft)
            self.check("confirm", pulls=[{**PR, "direct": False, "draft": draft}])

    def test_conflicts_in_real_world_newcomer_signals(self):
        for text in ("I’d like to work on an issue. Could you please assign one to me?",
                     "This doesn't seem reproducible", "Cannot Reproduce — Likely Fixed"):
            with self.subTest(text=text):
                msg = comment(text)
                row = self.check("confirm", comments=[msg])
                self.assertEqual(row["checks"][1]["url"], msg["html_url"])
        self.check("confirm", labels=[{"name": "good first issue"}, {"name": "Waiting for: Demand"}])
        self.check("taken", comments=[comment("Cannot reproduce")], pulls=[PR])

    def test_not_merged_vs_merged_but_open(self):
        closed = {**PR, "state": "closed"}
        self.check("recommended", pulls=[closed])
        self.check("confirm", pulls=[{**closed, "merged_at": "2026-12-01T09:00:00Z"}])
        self.check("taken", pulls=[closed, PR])

    def test_merged_pr_requires_unambiguous_current_maintainer_confirmation(self):
        merged = {**PR, "state": "closed", "merged_at": "2026-11-30"}
        msg = comment("This issue is fully fixed by #8.", "MEMBER")
        self.check("excluded", pulls=[merged], comments=[msg])
        self.check("confirm", pulls=[merged], comments=[msg], updated_at="2026-12-03T00:00:00Z")
        self.check("confirm", pulls=[merged], comments=[comment(msg["body"])])
        self.check("confirm", pulls=[{**merged, "direct": False}], comments=[msg])
        self.check("confirm", pulls=[merged], comments=[comment("This issue is fully fixed by #9.", "MEMBER")])

    def test_explicit_exclusions_have_priority(self):
        for info in ({"archived": True}, {"locked": True}, {"state": "closed"}):
            self.check("excluded", **info, assignees=[{}], gaps=["评论分页不完整"])
        self.check("excluded", comments=[comment("We are no longer accepting PRs", "OWNER")])

    def test_partial_checks_never_produce_green(self):
        for gap, idx in (("评论分页未完成", 1), ("PR 查询权限不足", 2), ("时间线限流", 2)):
            result = self.check("confirm", gaps=[gap])
            self.assertEqual(result["checks"][idx]["state"], "unknown")
            self.assertIn(gap, result["reason"])
            result = self.check("taken", assignees=[{}], gaps=[gap])
            self.assertIn(gap, result["reason"])
        self.check("confirm", gaps=["请求失败"])

    def test_36h_cutoff_keeps_prior_occupancy(self):
        t = datetime(2026, 12, 1, tzinfo=timezone.utc)
        limit = t + timedelta(hours=36)
        stamp = t.isoformat().replace("+00:00", "Z")

        def at(now, pulls=()):
            return evaluate(ISSUE, [], pulls, [], checked_at=stamp, now=now)

        self.assertEqual(at(limit)["status"], "recommended")
        late = limit + timedelta(seconds=1)
        self.assertEqual(at(late)["status"], "confirm")
        self.assertEqual(at(late, [PR])["status"], "taken")
        self.assertIn("36", at(late, [PR])["reason"])
