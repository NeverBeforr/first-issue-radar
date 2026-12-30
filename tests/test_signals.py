"""Offline v0.2 examples. No public usernames or real comment bodies are persisted."""
from datetime import datetime, timezone
import unittest

from collector.rules import evaluate
from collector.work import group_key, work_kind


NOW = datetime(2026, 12, 12, tzinfo=timezone.utc)
ISSUE = {
    "repo": "demo/repo", "number": 42, "html_url": "https://github.com/demo/repo/issues/42",
    "state": "open", "locked": False, "assignees": [], "labels": [{"name": "good first issue"}],
    "title": "Fix malformed memory buffer indexing", "body": "Check parse_disk_block() in src/io.py",
}


def comment(text, day=1, login="actor-a", role="NONE"):
    return {"body": text, "author_association": role, "created_at": f"2026-12-{day:02d}T08:00:00Z",
            "html_url": f"{ISSUE['html_url']}#issuecomment-{day}", "user": {"login": login, "type": "User"}}


def owner(text, day=2):
    return comment(text, day, "actor-m", "MEMBER")


def recent(body, **changes):
    return {"number": 7, "title": "Check buffer", "body": body, "state": "OPEN", "isDraft": False,
            "url": "https://github.com/demo/repo/pull/7", "updatedAt": "2026-12-05T00:00:00Z",
            "author": {"login": "actor-b"}, **changes}


class SignalTests(unittest.TestCase):
    def check(self, status, *comments, issue=ISSUE, prs=(), events=None):
        row = evaluate(issue, comments, [], [], recent_prs=prs, now=NOW)
        self.assertEqual(row["status"], status, row)
        if events is not None:
            self.assertEqual([e["type"] for e in row["events"]], events)
        return row

    def test_intents_and_progress_in_natural_language(self):
        for message, kind in (
            ("I’d like to work on the remaining cleanup.", "intent"),
            ("Could you assign this issue to me?", "claim"),
            ("Working on it!", "progress"),
            ("I'll handle it.", "intent"),
            ("Assigned this issue to @actor-a", "intent"),
            ("I have a working implementation and will send a patch tonight.", "progress"),
            ("我已经在本地完成了修改，明天提交 PR。", "progress"),
            ("This is only partially implemented.", "partial"),
        ):
            with self.subTest(message=message):
                self.check("confirm", comment(message), events=[kind])

    def test_inquiry_and_negation_do_not_assert_claims(self):
        self.check("recommended", comment("Is anyone working on this?"), events=["inquiry"])
        self.check("recommended", owner("I haven't assigned it to you."), events=[])
        self.check("recommended", owner("Thanks to all of you working on this."), events=[])
        self.check("recommended", comment("I started using this last week."), events=[])

    def test_natural_claims_and_workaround_language(self):
        for text in ("Taking this one!", "Claiming this", "I'll be taking this one.",
                     "I'd be interested in investigating", "Could I add a copy button?",
                     "I'd like to investigate this regression."):
            with self.subTest(text=text):
                self.check("confirm", comment(text))
        self.check("confirm", comment("Not repro, good to close the bug."), events=["resolution"])
        self.check("recommended", comment("I'm working on multiple remote servers."), events=[])
        self.check("recommended", comment("I am currently working on a proposal for GSoC."), events=[])
        self.check("recommended", comment("I implemented a new attempt to generate the error."), events=[])
        self.check("confirm", comment("I am currently working on this."), events=["progress"])
        self.check("confirm", comment("I prepared a fix."), events=["progress"])
        self.check("confirm", comment("Please assign me"), owner("I assigned you to another issue."),
                   events=["claim"])
        for label in ("needs triage", "needs-design", "bot-needs-human", "blocked"):
            self.check("confirm", issue={**ISSUE, "labels": ISSUE["labels"] + [{"name": label}]})

    def test_a_comment_about_a_completed_fix_requires_confirmation(self):
        for message in ("This one looks done already. PR #51 got merged today.",
                        "PR #51 was merged. Might be worth closing.",
                        "It seems to be implemented in the current version.",
                        "I fixed this in PR #51.", "这个功能已经实现。"):
            with self.subTest(message=message):
                result = self.check("confirm", comment(message), events=["resolution"])
                self.assertEqual(result["checks"][1]["url"], comment(message)["html_url"])
        for message in ("Is this done?", "This is done?", "This is not done.",
                        "Once this is done, update the docs.", "PR #51 was merged for another issue.",
                        "Until this is fixed, use the workaround.", "This shows where it is implemented.",
                        "> This issue is done.\nThat is an old quote.", "~~~\nThis is done.\n~~~"):
            with self.subTest(message=message):
                self.check("recommended", comment(message), events=[])
        self.check("taken", comment("This looks done."), issue={**ISSUE, "assignees": 1})
        self.check("taken", comment("This looks done."), prs=[recent("Closes #42")])

    def test_report_does_not_override_assignment_or_mistake_conditions_for_facts(self):
        for msg in ("This looks done. Assigned to @actor-a for verification.",
                    "Assigned to @actor-a. This seems resolved.",
                    "Assigned to @actor-a. This was already fixed."):
            self.check("taken", owner(msg), events=["confirmed"])
        for msg in ("如果这个功能已经实现，请补充文档。", "若这个问题已修复，请告诉我。",
                    "Until\nthis is fixed, use the workaround.", "If\nthis looks done, ping us."):
            self.check("recommended", comment(msg), events=[])
        self.check("taken", owner("This looks done."), owner("Assigned to @actor-a.", 3))
        self.check("taken", owner("Assigned to @actor-a."), owner("This looks done.", 3))
        first = owner("Assigned to @actor-a.")
        self.check("confirm", first, owner("This looks done. I unassigned @actor-a.", 3))
        for msg in ("PR #51 was merged. Might be worth closing #99.",
                    "PR #51 was merged. No need to close this issue.",
                    'Please remove the sentence "this is done" from the docs.'):
            self.check("recommended", comment(msg), events=[])
        self.check("confirm", comment("This issue looks\nresolved."), events=["resolution"])

    def test_closing_language_is_scoped_to_the_current_issue_and_paragraph(self):
        for msg in ("PR #51 was merged. We can close this issue now.",
                    "PR #51 was merged. Might be worth closing now.",
                    "PR #51 was merged, we can close this issue.",
                    "PR #51 was merged, please close this. Thanks!",
                    "PR #51 was merged.\n\nWorth closing this one, thanks.",
                    "This issue has been implemented\n\nAny suggestions for the next steps?"):
            with self.subTest(msg=msg):
                self.check("confirm", comment(msg), events=["resolution"])
        for msg in ('Please remove the sentence "this is\ndone" from the docs.',
                    "PR #51 was merged. We can close this PR now.",
                    "PR #51 was merged. Worth closing another ticket.",
                    "PR #51 was merged, close this issue #99.",
                    "PR #51 was merged, no need to close this issue now."):
            with self.subTest(msg=msg):
                self.check("recommended", comment(msg), events=[])

    def test_ignored_bot_code_and_quotes(self):
        for msg in (comment("I will take this", login="test[bot]"),
                    {**comment("/assign"), "user": {"type": "Bot"}},
                    comment("> I can take this\nThanks!"), comment("~~~\nI will take this\n~~~"),
                    comment("<!-- please assign me -->")):
            with self.subTest(msg=msg):
                self.check("recommended", msg, events=[])

    def test_assignment_scope_is_local_to_the_sentence_and_target(self):
        for extra in ("Please don't change the interface.", "Any questions?", "No rush."):
            self.check("taken", owner("I've assigned this to @actor-a. " + extra), events=["confirmed"])
        self.check("confirm", owner("Is this assigned to @actor-a?"))
        self.check("confirm", owner("It's yours if you'd like it."))
        self.check("recommended", owner("I haven't assigned it to you."), events=[])
        self.check("confirm", owner("I unassigned @actor-b, @actor-a is still working on it."))
        self.check("taken", owner("Assigned to @actor-a. Assigned to @actor-b."),
                   owner("I unassigned @actor-a.", 3))
        self.check("taken", owner("Don't forget, I assigned this to @actor-a."))
        first = owner("Assigned to @actor-a.")
        self.check("taken", first, owner("I unassigned @actor-b, @actor-a is still working on it.", 3))
        self.check("taken", first, owner("@actor-a thanks for helping, unassigned @actor-b.", 3))
        self.check("recommended", first, owner("I unassigned @actor-a.", 3))
        self.check("taken", first, owner("I assigned this to @actor-b.", 3),
                   owner("I unassigned @actor-b. Thanks @actor-a.", 4))

    def test_addressed_reply_cannot_be_reassigned_to_a_previous_claimant(self):
        for response in ("@actor-a,\nI've assigned this to you.", "Thanks @actor-a! It's yours.",
                         "@actor-a, I've assigned this to you.", "It's yours.\n@actor-a thanks.",
                         "Thanks @actor-a. Thanks @actor-c. It's yours."):
            with self.subTest(response=response):
                first = comment("Please assign me", login="actor-b")
                history = [first, owner("Assigned to @actor-b."), owner(response, 3)]
                self.check("taken", *history, owner("I unassigned @actor-b.", 4))
                self.check("taken", first, owner(response), owner("I unassigned @actor-b.", 3))
        self.check("recommended", owner("Thanks @actor-a! It's yours."), owner("I unassigned @actor-a.", 3))
        self.check("recommended", comment("Please assign me"), owner("It's yours."),
                   owner("I unassigned @actor-a.", 3))

    def test_withdrawal_is_specific_to_the_actor(self):
        history = [owner("It's yours @actor-a"), comment("/assign")]
        self.check("taken", *history, comment("Please unassign me", 3, "actor-b"),
                   events=["claim", "confirmed", "withdraw"])
        self.check("taken", *history, {**comment("Please unassign me", 3), "user": None})
        self.check("confirm", *history, comment("Please unassign me", 3))
        self.check("taken", *history, owner("We generally leave issues unassigned.", 3))
        self.check("recommended", *history, owner("Back up for grabs", 3))
        self.check("taken", *history, owner("Back up for grabs?", 3))

    def test_reopening_requires_maintainer(self):
        stop = owner("We are no longer accepting contributions")
        self.check("excluded", stop, comment("Up for grabs", 3))
        self.check("recommended", stop, owner("Up for grabs", 3), events=["resolution", "release"])

    def test_history_limits_and_privacy(self):
        messages = [comment("/claim secret-string", d) for d in range(1, 11)]
        row = self.check("confirm", *messages)
        self.assertEqual(len(row["events"]), 8)
        self.assertEqual(row["events"][0]["url"], messages[2]["html_url"])
        self.assertNotIn("actor-a", str(row))
        self.assertNotIn("secret-string", str(row))
        self.assertTrue(all(set(e) == {"type", "at", "url"} for e in row["events"]))
        self.check("confirm", {**comment("/claim"), "created_at": "bad"}, events=[])
        self.check("confirm", {**comment("/claim"), "created_at": "2026-02-01T00:00:00Z"},
                   events=["claim", "silent"])

    def test_pr_reference_strength_and_boundaries(self):
        for text in ("Fixes #42", "Resolves demo/repo#42", "Closes https://github.com/demo/repo/issues/42",
                     "See #42\nFixes #42"):
            with self.subTest(text=text):
                self.check("taken", prs=[recent(text)], events=["pr_open"])
        for text in ("Fixes #420", "Fixes other/repo#42", "> Fixes #42",
                     "Fixes https://github.com/other/repo/issues/42"):
            with self.subTest(text=text):
                self.check("recommended", prs=[recent(text)], events=[])
        self.check("taken", prs=[recent("Fixes #42", isDraft=True)], events=["pr_draft"])
        self.check("confirm", prs=[recent("Part 1 of #42")], events=["partial"])
        self.check("confirm", prs=[recent("Contributes to #42")], events=["partial"])
        self.check("confirm", prs=[recent("Related to #42")], events=["pr_reference"])
        self.check("confirm", prs=[recent("This does not fix #42")], events=["pr_reference"])

    def test_explicit_reference_outside_recent_window_keeps_partial_scope(self):
        for text in ("* Resolves: part of #42", "- Contributes to #42", "This is **part 1 of #42**."):
            linked = dict(html_url=recent("")["url"], number=7, state="open", merged_at=None,
                          direct=False, draft=True, body=text, updated_at=recent("")["updatedAt"])
            row = evaluate(ISSUE, [], [linked], [], recent_prs=[], now=NOW)
            self.assertEqual(row["status"], "confirm")
            self.assertEqual(row["events"][0]["type"], "partial")
            self.assertNotIn(text, str(row))

    def test_other_targets_and_unrelated_partial_text(self):
        self.check("recommended", prs=[recent("Closes #43. parse_disk_block()", title=ISSUE["title"])])
        self.check("confirm", prs=[recent("Related to #42, some results are partial")], events=["pr_reference"])
        self.check("confirm", prs=[recent("Partial fix for #42")], events=["partial"])
        self.check("recommended", prs=[recent("Fix a different InputError at parse_disk_block()")],
                   issue={**ISSUE, "body": "InputError at parse_disk_block()"})

    def test_matching_title_needs_independent_evidence(self):
        title = ISSUE["title"]
        self.check("recommended", prs=[recent("", title=title)])
        self.check("recommended", prs=[recent("parse_disk_block()")])
        self.check("confirm", prs=[recent("parse_disk_block()", title=title)], events=["pr_possible"])
        self.check("confirm", prs=[recent("", title=title, files={"nodes": [{"path": "src/io.py"}]})])
        self.check("confirm", comment("Please assign me", login="actor-b"), prs=[recent("", title=title)],
                   events=["claim", "pr_possible"])
        title = "parse_disk_block()"
        self.check("recommended", issue={**ISSUE, "title": title}, prs=[recent("", title=title)])
        self.check("recommended", prs=[recent("Fixes #42", url="https://github.com/other/repo/pull/7")])
        self.check("recommended", prs=[recent("Fixes #42", state="CLOSED")])


class WorkTypeTests(unittest.TestCase):
    def test_classify_by_deliverable(self):
        for title, label, expected in (
            ("Fix missing translations for validators", "bug", "content"),
            ("Add Japanese idiom", "good first issue", "content"),
            ("Add new theme: Dusk", "beginner", "content"),
            ("Document CI workflows", "enhancement", "docs"),
            ("Write a guide for using GitLab CI", "enhancement", "docs"),
            ("test(windows): try the installer and report", "test", "unknown"),
            ("PySpark doctest: list functions", "good first issue", "test"),
            ("feat(core): parse numeric suffixes", "good first issue", "code"),
            ("Write regression tests", "bug", "test"),
            ("Improve GitHub Actions", "good first issue", "tooling"),
            ("Add runnable example for dashboard", "docs", "code"),
            ("Refactor translation parser", "i18n", "code"),
            ("Do something", "good first issue", "unknown"),
        ):
            with self.subTest(title=title):
                self.assertEqual(work_kind(title, [label]), expected)

    def test_guided_series_and_research_deliverables(self):
        self.assertEqual(work_kind("feat: public registries: DE", [], "Write a source-validation note."), "docs")
        self.assertEqual(work_kind("feat: public registries: BE", [], "Implement the adapter."), "code")
        self.assertEqual(work_kind("Show extra help", ["enhancement"], "Do not change what the form does."), "content")
        self.assertEqual(work_kind("feat(cli): add --quiet for CI"), "code")
        self.assertEqual(work_kind("Support keyboard shortcut", [], "File: app/index.jsx"), "code")
        for kind, stem in (("test", "test: cover func in "), ("code", "feat(rules): detect ")):
            self.assertTrue(group_key(kind, stem + "one"))
            self.assertEqual(group_key(kind, stem + "one"), group_key(kind, stem + "two"))

    def test_group_only_recognized_templates(self):
        self.assertEqual(group_key("content", "Missing translations for French"),
                         group_key("content", "Missing translations for Italian"))
        self.assertIsNone(group_key("code", "Fix bug 10"))
        self.assertNotEqual(group_key("docs", "Document workflows"), group_key("docs", "Add quickstart"))
