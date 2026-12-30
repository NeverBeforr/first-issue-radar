"""S1 采集、隐私、快照与故障保护的离线检查。"""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from collector.__main__ import persist, restore, save
from collector.batch import combine, refresh, validate
from collector.github import FetchError, Unavailable, discover, recent_prs
from collector.snapshot import collect, excerpt, inspect_node, repository_info

STAMP = "2026-12-12T10:00:00Z"
NOW = datetime(2026, 12, 12, 10, tzinfo=timezone.utc)
CONFIG = dict(labels=["help wanted", "beginner"], repository="demo/repo", pages_per_label=2,
              area="工具", detail_limit=4, days_active=90)
SOURCE = dict(id="repo-a", nameWithOwner="demo/repo", description="demo", visibility="PUBLIC",
              isArchived=False, isDisabled=False, pushedAt=STAMP, primaryLanguage={"name": "Python"},
              stargazerCount=7, root={"__typename": "Blob"}, defaultBranchRef={"name": "main"})
REPO = repository_info(SOURCE, "工具", NOW, 90)


def conn(*nodes):
    return {"nodes": list(nodes), "totalCount": len(nodes)}


def item(**fields):
    return dict({
        "repository": SOURCE, "id": "ia", "number": 42, "title": "Fix documentation",
        "body": "## Bug Summary\nHelp example", "createdAt": STAMP, "updatedAt": STAMP,
        "state": "OPEN", "locked": False, "labels": conn({"name": "beginner"}),
        "assignees": conn(), "comments": conn(), "closedByPullRequestsReferences": conn(),
        "timelineItems": conn(),
    }, **fields)


def read(**fields):
    return inspect_node(item(**fields), REPO, STAMP)


def listing(*ids, more=False):
    return {"nodes": [{"id": n, "number": 42, "locked": False,
                       "createdAt": STAMP} for n in ids],
            "pageInfo": {"hasNextPage": more, "endCursor": "page2" if more else None}}


class CollectorTests(unittest.TestCase):
    def test_prescreen_orders_before_detail_but_never_decides_occupancy(self):
        def candidate(id_, title, *, pr=None, assigned=False):
            prs = conn({"state": pr}) if pr else conn()
            return dict(id=id_, title=title, matches=["beginner"], assignees={"totalCount": int(assigned)},
                        closedByPullRequestsReferences=prs)

        rows = [candidate("busy", "Add tests", pr="OPEN"), candidate("assigned", "Fix bug", assigned=True),
                candidate("words", "Add translations"), candidate("guide", "Update docs"),
                candidate("unknown", "Do something"), candidate("merged", "Fix bug", pr="MERGED"),
                candidate("tests", "Add unit tests")]
        with patch("collector.snapshot.discover", return_value=(SOURCE, rows, [])), \
                patch("collector.snapshot.repository_info", return_value=REPO.copy()), \
                patch("collector.snapshot.recent_prs", return_value=[]), \
                patch("collector.snapshot.details", return_value=[]) as details:
            _, _, scope = collect(dict(CONFIG, detail_limit=3))
        details.assert_called_once_with(["merged", "tests", "unknown"])
        self.assertEqual(scope["candidate_count"], 7)
        self.assertEqual(scope["selected_count"], 3)

    def test_recent_pull_recheck_never_exports_author_or_source_text(self):
        candidate = dict(id="ia", title="Add tests")
        pr = dict(state="OPEN", title="Fix regression", body="Fixes #42\nprivate-pr-body",
                  author={"login": "private-author"}, updatedAt=STAMP, number=43,
                  isDraft=False, url=REPO["url"] + "/pull/43")
        with patch("collector.snapshot.discover", return_value=(SOURCE, [candidate], [])), \
                patch("collector.snapshot.repository_info", return_value=REPO.copy()), \
                patch("collector.snapshot.details", return_value=[item()]), \
                patch("collector.snapshot.recent_prs", return_value=[pr]) as recent:
            data = combine({CONFIG["repository"]: collect(CONFIG)})
        row = data["issues.json"]["items"][0]
        recent.assert_called_once()
        self.assertEqual(row["status"], "taken")
        self.assertIn(pr["url"], [e["url"] for e in row["events"]])
        self.assertNotIn("private-author", json.dumps(data))
        self.assertNotIn("private-pr-body", json.dumps(data))

    def test_repeated_templates_and_non_green_candidates_do_not_spend_topup_budget(self):
        candidates = [
            dict(id="one", title="Missing translations for French"),
            dict(id="two", title="Missing translations for Greek"),
            dict(id="three", title="Update docs"),
            dict(id="old", title="Implement feature", updatedAt="2020-01-01T00:00:00Z"),
            dict(id="long", title="Implement feature", comments={"totalCount": 61}),
            dict(id="help", title="Add tests", matches=["help wanted"]),
            dict(id="maybe", title="Consider a change", matches=["beginner"]),
        ]
        with patch("collector.snapshot.discover", return_value=(SOURCE, candidates, [])), \
                patch("collector.snapshot.repository_info", return_value=REPO.copy()), \
                patch("collector.snapshot.recent_prs", return_value=[]), \
                patch("collector.snapshot.details", return_value=[]) as details:
            scan = collect(dict(CONFIG, detail_limit=3))
        details.assert_called_once_with(["maybe", "one", "three"])
        self.assertEqual(scan.remaining(CONFIG), 0)

    def test_recent_pr_lookup_failure_is_a_gap_and_visibility_change_discards_source(self):
        with patch("collector.snapshot.discover", return_value=(SOURCE, [{"id": "ia"}], [])), \
                patch("collector.snapshot.repository_info", return_value=REPO.copy()), \
                patch("collector.snapshot.details", return_value=[item()]), \
                patch("collector.snapshot.recent_prs", side_effect=[FetchError(), Unavailable()]):
            _, rows, _ = collect(CONFIG)
            self.assertEqual(rows[0]["status"], "confirm")
            self.assertFalse(rows[0]["complete"])
            self.assertEqual(rows[0]["checks"][2]["state"], "unknown")
            with self.assertRaises(Unavailable):
                collect(CONFIG)
        for fields in (dict(visibility="PRIVATE"), dict(id="changed"), dict(isArchived=True)):
            with self.subTest(fields=fields), \
                    patch("collector.github.query", return_value={"repository": dict(SOURCE, **fields)}), \
                    self.assertRaises(Unavailable):
                recent_prs(REPO, 100)

    def test_pr_artifacts_are_not_issue_candidates(self):
        listing_page = listing("only-issue")
        listing_page["nodes"].extend([
            {"id": "pr", "locked": False, "pull_request": {}},
            {"id": "other", "locked": False, "__typename": "PullRequest"},
        ])
        data = {"repository": dict(SOURCE, l0=listing_page, l1=listing())}
        with patch("collector.github.query", return_value=data):
            _, rows, _ = discover(CONFIG)
        self.assertEqual([i["id"] for i in rows], ["only-issue"])

    def test_maintainer_evidence_is_separate_from_push_time(self):
        repo = REPO.copy()
        message = dict(author={"__typename": "User"}, body="See the tests.",
                       authorAssociation="MEMBER", url=repo["url"] + "/issues/42#issuecomment-1",
                       createdAt="2026-11-01T00:00:00Z")
        inspect_node(item(comments=conn(message)), repo, STAMP)
        self.assertEqual(repo["maintenance_url"], message["url"])
        self.assertEqual(repo["last_maintained_at"], message["createdAt"])
        self.assertNotEqual(repo["last_maintained_at"], repo["pushed_at"])

    def test_checklist_only_keeps_unfinished_work_in_the_excerpt(self):
        data = read(body="- [x] first item\n- [ ] create mock parser\n* [ ] add test cases")
        self.assertEqual(data["status"], "recommended")
        self.assertEqual(data["excerpt"], "- create mock parser - add test cases")

    def test_sparse_scope_and_external_prerequisites_are_yellow(self):
        for body in ("", "refs #123", "For reference: https://example.invalid",
                     "Requires a physical device to check.",
                     "Best after other API changes are merged.",
                     "Should we use dots or should the client add them?"):
            with self.subTest(body=body):
                self.assertEqual(read(body=body)["status"], "confirm")
        self.assertEqual(read(body="Add tests for the parser.")["status"], "recommended")
        self.assertEqual(read(body="", assignees=conn({"id": "other"}))["status"], "taken")

    def test_one_year_old_issue_and_waiting_label_are_not_green(self):
        self.assertEqual(read(updatedAt="2024-10-10T00:00:00Z")["status"], "confirm")
        labels = conn({"name": "good first issue"}, {"name": "Waiting for: Demand"})
        self.assertEqual(read(labels=labels)["status"], "confirm")

    def test_paged_label_union_prioritizes_newcomer_and_tracks_truncation(self):
        pages = [
            {"repository": dict(SOURCE, l0=listing("ib", "ia", more=True), l1=listing("ia"))},
            {"repository": dict(SOURCE, l0=listing("ia", more=True))},
        ]
        with patch("collector.github.query", side_effect=pages) as query:
            _, rows, truncated = discover(CONFIG)
        self.assertIn('after:"page2"', query.call_args.args[0])
        self.assertIn("issues(", query.call_args.args[0])
        self.assertEqual(truncated, ["help wanted"])
        self.assertEqual([x["id"] for x in rows], ["ia", "ib"])
        self.assertEqual(rows[0]["matches"], CONFIG["labels"])

    def test_same_number_in_two_repos_has_distinct_identity(self):
        src = dict(SOURCE, id="repo-b", nameWithOwner="demo/second")
        repo = repository_info(src, "工具", NOW, 90)
        second = inspect_node(item(repository=src, id="ib"), repo, STAMP)
        self.assertNotEqual(read()["id"], second["id"])
        self.assertEqual(second["url"], "https://github.com/demo/second/issues/42")
        with self.assertRaises(FetchError):
            read(repository=src)

    def test_active_window_and_repository_visibility(self):
        for changes in [{"visibility": "PRIVATE"}, {"isArchived": True}, {"isDisabled": True},
                        {"visibility": "INTERNAL"}]:
            with self.subTest(changes=changes), self.assertRaises(FetchError):
                repository_info(dict(SOURCE, **changes), "工具", NOW, 90)
        boundary = NOW + timedelta(days=90)
        self.assertEqual(repository_info(SOURCE, "工具", boundary, 90), REPO)
        with self.assertRaises(FetchError):
            repository_info(SOURCE, "工具", boundary + timedelta(seconds=1), 90)

    def test_collect_discards_closed_or_locked_before_export(self):
        with patch("collector.snapshot.discover", return_value=(SOURCE, [], [])), \
                patch("collector.snapshot.details", return_value=[item(state="CLOSED"), item(locked=True)]):
            with patch("collector.snapshot.repository_info", return_value=REPO):
                _, rows, _ = collect(CONFIG)
        self.assertFalse(rows)

    def test_incomplete_detail_blocks_green(self):
        for name in ("comments", "assignees", "timelineItems", "closedByPullRequestsReferences"):
            with self.subTest(name=name):
                task = read(**{name: None})
                self.assertFalse(task["complete"])
                self.assertEqual(task["status"], "confirm")
        data = read(comments={"totalCount": 61, "nodes": []})
        self.assertEqual(data["checks"][1]["state"], "unknown")

    def test_linked_pr_and_comment_do_not_publish_content(self):
        pr = dict(repository=SOURCE, number=43, url="https://github.com/demo/repo/pull/43",
                  isDraft=True, state="OPEN", mergedAt=None, __typename="PullRequest")
        ref = {"source": pr, "willCloseTarget": False}
        comment = dict(author={"login": "hidden-user", "__typename": "User"}, body="private-comment-text",
                       authorAssociation="NONE", url=REPO["url"]+"/issues/42#issuecomment-1", createdAt=STAMP)
        task = read(timelineItems=conn(ref), comments=conn(comment), closedByPullRequestsReferences=conn(pr))
        self.assertEqual(task["status"], "taken")
        self.assertEqual(task["checks"][2]["url"], pr["url"])
        self.assertNotIn("hidden-user", json.dumps(task))
        self.assertNotIn("private-comment-text", json.dumps(task))
        private = dict(pr, repository={"visibility": "PRIVATE"})
        task = read(closedByPullRequestsReferences=conn(private))
        self.assertEqual(task["status"], "confirm")
        self.assertNotIn(pr["url"], json.dumps(task))

    def test_plaintext_credential_lines_are_removed_before_export(self):
        for line in ("Authorization: Basic mock-value", "GITHUB_TOKEN=mock-value",
                     "x-api-key: mock-value", "AWS_SECRET_ACCESS_KEY = 'mock-value'",
                     '  "refresh_token": "mock-value with spaces"', "Authorization: token mock-value"):
            with self.subTest(line=line):
                cleaned = excerpt("Public context.\n" + line + "\nDetails here.")
                self.assertNotIn("mock-value", cleaned)
                self.assertIn("Public context.", cleaned)
                self.assertIn("Details here.", cleaned)

    def test_safe_excerpt(self):
        text = excerpt("Title\n### Feature Summary\nMissing docs.\n~~~js\ncode example\n~~~\n"
                       "mail@example.invalid C:\\Users\\person\\x /home/person/file https://example.invalid/a\n"
                       "<script> Authorization: Bearer xyz")
        self.assertIn("Missing docs.", text)
        for line in ("Authorization:\nBearer mock-value", "password:\n  mock-value",
                     "Authorization: Bearer\nmock-value", "Authorization:\r\nBasic\r\nmock-value",
                     "<b>Authorization</b>: Basic mock-value", "GITHUB_TOKEN\n=\nmock-value",
                     "Authorization: <span>Bearer</span>\n mock-value",
                     'Authorization: "Bearer\nmock-value"', "Token:\n   token mock-value"):
            with self.subTest(field=line):
                cleaned = excerpt("Intro\n" + line + "\nPublic ending.")
                self.assertNotIn("mock-value", cleaned)
                self.assertIn("Public ending.", cleaned)
        for s in ["Title", "Summary", "code example", "person", "example.invalid", "<script>", "xyz"]:
            self.assertNotIn(s, text)

    def test_short_task_section_ignores_template_and_tables(self):
        body = ("![Time: <1 minute](https://example.invalid/badge)\n**Labels:** foo\n"
                "---\n### Your Task\n\nAdd a community note.\n\n### Instructions\n"
                "8. Wait for review!\n---\n| | |\n|---|---|")
        self.assertEqual(excerpt(body), "Add a community note.")
        self.assertEqual(excerpt("intro\n---\n| | |\n|---|---|\n2.\nhelps"), "intro helps")

    def test_database_refresh_and_partial_write_rollback(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            scope = dict(checked_count=1, truncated_labels=[])
            for _ in range(2):
                result = save(root, REPO, [read()], scope)
            public = root / "public" / "data"
            files = {p: p.read_bytes() for p in public.glob("*.json")}
            self.assertEqual(len(files), 3)
            self.assertEqual({json.loads(b)["batch_id"] for b in files.values()}, {result["batch_id"]})
            for invalid in ([], [read(), read()]):
                with self.assertRaises(ValueError):
                    save(root, REPO, invalid, scope)
            original = Path.replace

            def fail(path, dest):
                if path.name == "repositories.json":
                    raise OSError("simulated failure")
                return original(path, dest)

            with patch.object(Path, "replace", fail), self.assertRaises(OSError):
                save(root, REPO, [read()], scope)
            self.assertTrue(all(p.read_bytes() == b for p, b in files.items()))
            db = sqlite3.connect(root / ".local" / "collector" / "pulse.db")
            try:
                self.assertEqual(db.execute("select count(*) from issues").fetchone()[0], 1)
                self.assertEqual(db.execute("select count(*) from batches").fetchone()[0], 2)
            finally:
                db.close()


class MultiRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.first = REPO["full_name"]
        self.second = "demo/second"
        self.config = dict(CONFIG, repositories={self.first: "工具", self.second: "工具"})
        source = dict(SOURCE, id="repo-b", nameWithOwner=self.second)
        repo = repository_info(source, "工具", NOW, 90)
        task = inspect_node(item(repository=source, id="ib"), repo, STAMP)
        self.results = {self.first: (REPO, [read()], {}), self.second: (repo, [task], {})}

    def test_partial_failure_demotes_stale_and_reuses_time(self):
        prior = {self.first: (REPO, [read()])}
        def attempt(cfg):
            if cfg["repository"] == self.first:
                raise FetchError("timeout")
            return self.results[self.second]

        with patch("collector.batch.collect", side_effect=attempt):
            data = refresh(self.config, prior, "snapshot")
        self.assertEqual(data["metadata.json"]["stale_repos"], 1)
        self.assertEqual(data["metadata.json"]["checked_count"], 1)
        self.assertEqual(data["metadata.json"]["counts"], {"confirm": 1, "recommended": 1})
        self.assertEqual(data["repositories.json"]["items"][0]["recommended_count"], 0)
        stale = data["issues.json"]["items"][0]
        self.assertEqual(stale["checked_at"], STAMP)
        self.assertFalse(stale["complete"])
        self.assertEqual(stale["status"], "confirm")

    def test_topups_share_daily_budget_stop_at_target_and_reuse_pr_list(self):
        def run(**options):
            config = dict(self.config, detail_limit=2, batch_size=2, **options)
            sources = {self.first: SOURCE, self.second: dict(SOURCE, id="repo-b", nameWithOwner=self.second)}
            pool = {}
            for name, src in sources.items():
                pool[name] = [item(id=src["id"] + str(k), number=k, repository=src, title="Add unit tests")
                              for k in range(1, 9)]
            nodes = {i["id"]: i for group in pool.values() for i in group}

            def discover_rows(cfg):
                name = cfg["repository"]
                return sources[name], pool[name], []

            with patch("collector.snapshot.discover", side_effect=discover_rows), \
                    patch("collector.snapshot.datetime") as clock, \
                    patch("collector.snapshot.recent_prs", return_value=[]) as recent, \
                    patch("collector.snapshot.details", side_effect=lambda ids: [nodes[key] for key in ids]):
                clock.now.return_value = NOW
                clock.fromisoformat.side_effect = datetime.fromisoformat
                data = refresh(config, {}, "cold")
            self.assertEqual(recent.call_count, 2)
            actual = [r["issue_count"] for r in data["repositories.json"]["items"]]
            meta = data["metadata.json"]
            self.assertEqual(meta["candidate_count"], 16)
            self.assertEqual(meta["selected_count"], sum(actual))
            self.assertTrue(meta["partial"])
            return actual

        self.assertEqual(run(daily_budget=7, max_details_per_repo=6, target_practice=5), [4, 3])
        self.assertEqual(run(daily_budget=20, max_details_per_repo=6, target_practice=2), [2, 2])
        self.assertEqual(run(daily_budget=20, max_details_per_repo=3, target_practice=5), [3, 3])
        self.assertEqual(run(daily_budget=3, max_details_per_repo=3, target_practice=5), [2, 1])

    def test_collector_gate_rejects_unsafe_nested_evidence_before_sqlite(self):
        data = combine(self.results)
        data["issues.json"]["items"][0]["events"] = [
            {"type": "claim", "at": STAMP, "url": REPO["url"] + "/issues/42#issuecomment-5",
             "login": "not allowed"}]
        with TemporaryDirectory() as folder, self.assertRaises(ValueError):
            persist(Path(folder), data)

    def test_ineligible_source_never_retains_previous_rows(self):
        prior = {self.first: (REPO, [read()])}
        data = combine({**self.results, self.first: Unavailable()}, prior)
        self.assertEqual(data["metadata.json"]["skipped_repos"], 1)
        self.assertEqual([i["id"] for i in data["issues.json"]["items"]], ["ib"])

    def test_snapshot_restore_without_local_database_and_pr_only_change(self):
        with TemporaryDirectory() as folder:
            base = Path(folder)
            previous = combine(self.results)
            persist(base, previous)
            self.assertEqual(restore(base)[1], "sqlite")
            clean = base / "fresh"
            target = clean / "public/data"
            target.mkdir(parents=True)
            for file, value in previous.items():
                (target / file).write_text(json.dumps(value), encoding="utf8")
            prior, source = restore(clean)
            self.assertEqual(source, "snapshot")
            self.assertEqual(len(prior), 2)
            pr = dict(repository=SOURCE, number=49, url=REPO["url"] + "/pull/49",
                      isDraft=False, state="OPEN", mergedAt=None, __typename="PullRequest")
            changed = read(closedByPullRequestsReferences=conn(pr))
            self.results[self.first] = REPO, [changed], {}
            with patch("collector.batch.collect", side_effect=lambda cfg: self.results[cfg["repository"]]):
                data = refresh(self.config, prior, source)
            self.assertEqual(data["metadata.json"]["retained_count"], 2)
            self.assertEqual(data["issues.json"]["items"][0]["status"], "taken")
            persisted = persist(clean, data)
            self.assertEqual(persisted["counts"]["taken"], 1)
            self.assertEqual(persisted["restored_from"], "snapshot")

    def test_bad_snapshot_rejected_and_all_failed_preserves_files(self):
        with TemporaryDirectory() as folder:
            base = Path(folder)
            prior = combine(self.results)
            persist(base, prior)
            out = base / "public/data"
            files = {p: p.read_bytes() for p in out.glob("*.json")}
            with patch("collector.batch.collect", side_effect=FetchError()), self.assertRaises(ValueError):
                persist(base, refresh(self.config, *restore(base)))
            self.assertTrue(all(p.read_bytes() == original for p, original in files.items()))
            prior["issues.json"]["batch_id"] = "mixed"
            with self.assertRaises(ValueError):
                validate(prior)
            with TemporaryDirectory() as blank:
                target = Path(blank) / "public/data"
                target.mkdir(parents=True)
                (target / "metadata.json").write_text("{", encoding="utf8")
                self.assertEqual(restore(Path(blank)), ({}, "cold"))
