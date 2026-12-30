"""Offline checks for the downloadable viewer. All HTTP requests are simulated."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts import release, serve_release as viewer


def public_sample():
    stamp = datetime.now(timezone.utc).isoformat()
    batch = "a" * 32
    repo = {"id": "r", "url": "https://github.com/sample/demo", "full_name": "sample/demo", "issue_count": 50}
    issues = [
        {"id": str(i), "repo_id": "r", "number": i, "url": repo["url"] + f"/issues/{i}",
         "complete": True, "status": "confirm",
         "checks": [{"key": k, "state": "clear"} for k in ("comments", "assignee", "pr")]}
        for i in range(1, 51)
    ]
    return {
        "metadata": {"batch_id": batch, "generated_at": stamp, "schema_version": 2, "ttl_hours": 36,
                     "issue_count": 50, "checked_count": 50, "successful_repos": 1, "repository_count": 1,
                     "counts": {"confirm": 50}},
        "issues": {"batch_id": batch, "items": issues},
        "repositories": {"batch_id": batch, "items": [repo]},
    }


def response(data, url):
    body = BytesIO(json.dumps(data).encode())
    body.status = 200
    body.geturl = lambda: url
    return body


def request(handler, path, host="127.0.0.1:4185", method="GET"):
    data = f"{method} {path} HTTP/1.1\r\nHost: {host}\r\n\r\n".encode()
    output = BytesIO()
    stream = SimpleNamespace(makefile=lambda *args: BytesIO(data), sendall=output.write)
    handler(stream, ("127.0.0.1", 1234), SimpleNamespace(server_port=4185))
    return output.getvalue()


class ReleaseTests(unittest.TestCase):
    def test_distribution_is_repeatable_and_excludes_raw_data(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            pages = root / ".output/pages"
            (pages / "_nuxt").mkdir(parents=True)
            (pages / "data").mkdir()
            (root / "scripts").mkdir()
            (root / "package.json").write_text('{"version":"0.1.0"}', encoding="utf8")
            for f in ("LICENSE", "scripts/serve_release.py", "scripts/snapshot.py"):
                (root / f).write_text("test", encoding="utf8")
            for f in ("index.html", "pulse.svg", "LICENSE.txt", "_nuxt/main.js", "_nuxt/main.css"):
                (pages / f).write_text("test", encoding="utf8")
            (pages / "data/issues.json").write_text("private", encoding="utf8")
            (pages / ".env").write_text("private", encoding="utf8")
            target, checksum = release.build(root, root / "dist")
            self.assertEqual(target.name, "first-issue-radar-v0.1.0-static.zip")
            first = target.read_bytes()
            self.assertEqual(checksum.read_text().strip(), f"{sha256(first).hexdigest()}  {target.name}")
            with ZipFile(target) as archive:
                self.assertIsNone(archive.testzip())
                self.assertTrue(all(p.startswith("first-issue-radar/") for p in archive.namelist()))
                self.assertIn("first-issue-radar/start.py", archive.namelist())
                self.assertIn("first-issue-radar/LICENSE", archive.namelist())
                self.assertFalse(any("/data/" in p or ".env" in p for p in archive.namelist()))
            release.build(root, root / "dist")
            self.assertEqual(first, target.read_bytes())
            (pages / "_nuxt/snapshot.json").write_text("private", encoding="utf8")
            with self.assertRaises(ValueError):
                release.build(root, root / "dist")

    def test_current_public_snapshot_only(self):
        data = public_sample()
        old = public_sample()
        old["metadata"]["generated_at"] = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
        self.assertIsNone(viewer.NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.invalid"))
        with patch.object(viewer, "build_opener") as opener:
            fetch = opener.return_value.open
            fetch.side_effect = [response(old, viewer.SOURCES[0]), response(data, viewer.SOURCES[1])]
            self.assertEqual(viewer.fetch_batch(), data)
            version = json.loads((release.ROOT / "package.json").read_text(encoding="utf8"))["version"]
            self.assertEqual(dict(opener.return_value.addheaders)["User-Agent"], "First-Issue-Radar/" + version)
            self.assertEqual([c.args[0] for c in fetch.call_args_list], list(viewer.SOURCES))
            data["issues"]["batch_id"] = "b" * 32
            fetch.side_effect = [response(data, viewer.SOURCES[0]), OSError()]
            self.assertIsNone(viewer.fetch_batch())

    def test_virtual_routes_and_no_fallback_to_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "_nuxt").mkdir()
            (root / "data").mkdir()
            (root / "index.html").write_text("site", encoding="utf8")
            (root / "_nuxt/test.js").write_text("script", encoding="utf8")
            (root / "data/issues.json").write_text("stale", encoding="utf8")
            handler = viewer.make_handler(root)
            self.assertIn(b"200 OK", request(handler, "/?language=JavaScript"))
            self.assertIn(b"Content-Type: text/javascript", request(handler, "/_nuxt/test.js"))
            self.assertIn(b"403", request(handler, "/", host="example.invalid"))
            self.assertIn(b"501", request(handler, "/", method="POST"))
            for p in ("/../start.py", "/%2e%2e/.env", "/_nuxt/", "/data/", "/_nuxt/../start.py"):
                self.assertIn(b"404", request(handler, p))
            with patch.object(viewer, "fetch_batch", side_effect=[public_sample(), None]) as fetch:
                for name in viewer.NAMES:
                    self.assertIn(b"200 OK", request(handler, f"/data/{name}.json"))
                self.assertEqual(fetch.call_count, 1)
                failed = request(handler, "/data/issues.json")
                self.assertIn(b"503", failed)
                self.assertNotIn(b"stale", failed)
