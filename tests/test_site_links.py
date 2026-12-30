"""Offline contract checks for both Pages projects, package metadata and localized READMEs."""
import json
from pathlib import Path
import unittest
from html import unescape

from scripts import release, serve_release

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://first-issue-radar.pages.dev"
REPO = "NeverBeforr/first-issue-radar"


def read(path):
    return (ROOT / path).read_text(encoding="utf8")


class SiteLinks(unittest.TestCase):
    def test_documentation_uses_main_workflows_and_latest_release(self):
        for f in ["README.md", "docs/i18n/README.zh-CN.md", "docs/i18n/README.ja.md"]:
            with self.subTest(f=f):
                md = unescape(read(f))
                self.assertIn(SITE + "/?lang=", md)
                self.assertNotIn("pulse-oss.pages.dev", md)
                self.assertNotRegex(md, r"releases/(tag|download)/v\d|badge/Release-v\d")
                self.assertIn(f"github.com/{REPO}/releases/latest", md)
                self.assertIn(f"img.shields.io/github/v/release/{REPO}?", md)
                for workflow in ("web.yml", "refresh.yml"):
                    self.assertTrue((ROOT / ".github/workflows" / workflow).is_file())
                    self.assertIn(f"github.com/{REPO}/actions/workflows/{workflow}", md)
                    self.assertIn(f"img.shields.io/github/actions/workflow/status/{REPO}/{workflow}?branch=main", md)

    def test_viewer_and_web_app_share_origin(self):
        pkg = json.loads(read("package.json"))
        lock = json.loads(read("package-lock.json"))
        self.assertEqual(pkg["version"], lock["version"])
        self.assertEqual(pkg["version"], lock["packages"][""]["version"])
        self.assertEqual(pkg["homepage"], SITE + "/")
        self.assertIn(f"siteUrl = '{SITE}'", read("utils/brand.ts"))
        self.assertEqual(serve_release.SOURCES[0], SITE + "/api/v2/snapshot")
        self.assertIn(SITE + "/", release.GUIDE)
        self.assertNotIn("pulse-oss.pages.dev", release.GUIDE)

    def test_legacy_project_keeps_the_original_api(self):
        self.assertEqual(read("legacy-pages/_redirects").strip(), f"/* {SITE}/:splat 302")
        routes = json.loads(read("legacy-pages/_routes.json"))
        current = json.loads(read("public/_routes.json"))
        self.assertEqual(current, dict(routes, include=routes["include"] + ["/api/v2/recheck"]))
        self.assertTrue((ROOT / "functions/api/v2/recheck.js").is_file())
        self.assertEqual(routes["include"], ["/api/snapshot", "/api/v2/snapshot"])
        self.assertTrue((ROOT / "functions/api/v2/snapshot.js").is_file())
        self.assertEqual(routes["exclude"], [])
        self.assertTrue((ROOT / "functions/api/snapshot.js").is_file())
        self.assertFalse((ROOT / "public/_redirects").exists())
