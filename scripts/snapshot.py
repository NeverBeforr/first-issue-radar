"""Gate public snapshots and hydrate the collector from a previous public batch."""
from collections import Counter
from datetime import datetime, timezone
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "public/data"
NAMES = ("metadata", "repositories", "issues")
ISSUE_KEYS = set("id repo_id number title url excerpt labels updated_at created_at comments_count "
                 "stale_source has_repro checked_at complete status reason checks kind difficulty difficulty_reason "
                 "work_type template_key events".split())
REPO_KEYS = set("id full_name url last_maintained_at maintenance_url refresh_status description area "
                "language stars pushed_at contributing_url source candidate_count truncated_labels "
                "issue_count recommended_count".split())
CHECK_KEYS = {"key", "state", "detail", "url"}
WORK_TYPES = {"code", "test", "tooling", "docs", "content", "unknown"}
EVENT_TYPES = set("inquiry intent claim confirmed progress withdraw release resolution partial "
                  "pr_open pr_draft pr_reference pr_possible pr_merged pr_closed silent".split())
REPO_URL = r"https://github\.com/[A-Za-z0-9-]+/(?!\.\.?/)[A-Za-z0-9_.-]+"
PR_URL = re.compile(REPO_URL + r"/pull/[1-9]\d*")
META_KEYS = set("schema_version batch_id generated_at last_success_at ttl_hours issue_count checked_count "
                "candidate_count selected_count configured_repos repository_count successful_repos failed_repos "
                "stale_repos skipped_repos counts truncated_labels partial restored_from new_count "
                "retained_count removed_count".split())
UNSAFE = re.compile(
    r"(?i)\b[\w.+-]+@[\w.-]+\.\w+|(?:[a-z]:[\\/]+users[\\/]|/home/|/users/)"
    r"|\b(?:gh[pousr]_|github_pat_|sk-)[\w-]{12,}|-----BEGIN [A-Z ]*PRIVATE KEY"
    r"|(?:authorization|password|api[_-]?key|github_token)\s*[:=]\s*\w+")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def validate_evidence(issue):
    """Shared by the local collector, release archive and public refresh gate."""
    require(set(issue) <= ISSUE_KEYS, "Unapproved issue field")
    require(re.fullmatch(REPO_URL + r"/issues/[1-9]\d*", issue["url"]), "Invalid issue link")
    comment = re.compile(re.escape(issue["url"]) + r"#issuecomment-[1-9]\d*")
    checks = issue["checks"]
    require(len(checks) == 3 and {c["key"] for c in checks} == {"assignee", "comments", "pr"}, "Missing signals")
    for check in checks:
        require(set(check) <= CHECK_KEYS and check["state"] in ("clear", "found", "unknown")
                and isinstance(check.get("detail", ""), str), "Invalid signal")
        url = check.get("url")
        if url is not None:
            require(isinstance(url, str) and (url == issue["url"] or comment.fullmatch(url)
                                             or PR_URL.fullmatch(url)), "Invalid signal link")
    if issue["status"] == "recommended":
        require(issue["complete"] and not issue.get("stale_source")
                and all(c["state"] == "clear" for c in checks), "Unsafe recommendation")
    # Old v2 batches lack all three fields and can still be restored.
    work = issue.get("work_type", "unknown")
    require(isinstance(work, str) and work in WORK_TYPES, "Invalid work type")
    key = issue.get("template_key")
    if key is not None:
        require(work in ("docs", "content", "code", "test") and isinstance(key, str)
                and re.fullmatch(work + "-[a-f0-9]{12}", key), "Invalid template key")
    events = issue.get("events", [])
    require(isinstance(events, list) and len(events) <= 8, "Invalid timeline")
    for event in events:
        require(isinstance(event, dict) and set(event) == {"type", "at", "url"}, "Invalid event fields")
        kind, at, url = event["type"], event["at"], event["url"]
        require(isinstance(kind, str) and kind in EVENT_TYPES, "Invalid event type")
        require(isinstance(url, str) and (comment.fullmatch(url) or PR_URL.fullmatch(url)), "Invalid event link")
        require(isinstance(at, str) and re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)", at), "Invalid event timestamp")
        datetime.fromisoformat(at.replace("Z", "+00:00"))


def validate(data, *, publishing=False):
    require(set(data) == set(NAMES), "Unexpected bundle")
    meta = data["metadata"]
    require(set(meta) <= META_KEYS and meta["schema_version"] == 2 and meta["ttl_hours"] == 36, "Invalid metadata")
    require(re.fullmatch("[0-9a-f]{32}", meta["batch_id"]), "Invalid batch ID")
    for key in NAMES[1:]:
        require(set(data[key]) == {"batch_id", "items"} and data[key]["batch_id"] == meta["batch_id"], "Mixed batches")
    repos = data["repositories"]["items"]
    issues = data["issues"]["items"]
    owners = {r["id"]: r["url"] for r in repos}
    require(len(owners) == len(repos) == meta["repository_count"], "Repository count mismatch")
    require(len({i["id"] for i in issues}) == len(issues) == meta["issue_count"], "Issue count mismatch")
    require(issues and meta["successful_repos"] > 0 and meta["checked_count"] > 0, "Empty batch")
    require(sum(bool(i["complete"]) for i in issues) == meta["checked_count"], "Bad checked count")
    require(dict(Counter(i["status"] for i in issues)) == meta["counts"], "Bad status totals")
    if publishing:
        require(meta["successful_repos"] >= 1 and meta["checked_count"] >= 50, "Insufficient coverage for public refresh")
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(meta["generated_at"])).total_seconds()
        require(-300 <= age <= 36 * 3600, "Outdated batch")
    for r in repos:
        require(set(r) <= REPO_KEYS and r["url"] == "https://github.com/" + r["full_name"], "Bad repository")
        require(r["issue_count"] == sum(i["repo_id"] == r["id"] for i in issues), "Bad repository totals")
    for i in issues:
        require(i["url"] == f"{owners[i['repo_id']]}/issues/{i['number']}", "Bad issue")
        validate_evidence(i)
    require(not UNSAFE.search(json.dumps(data, ensure_ascii=False)), "Sensitive text detected; not publishing")
    return data


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=("pack", "restore", "verify"))
    ap.add_argument("bundle", type=Path)
    args = ap.parse_args()
    if args.action == "pack":
        data = validate({name: read(DATA / f"{name}.json") for name in NAMES}, publishing=True)
        write(args.bundle, data)
    else:
        data = validate(read(args.bundle))
        if args.action == "restore":
            if any((DATA / f"{name}.json").exists() for name in NAMES):
                raise ValueError("Only restore in a clean checkout")
            for name in NAMES:
                write(DATA / f"{name}.json", data[name])
        else:
            for name in NAMES:
                require(read(ROOT / ".output/public/data" / f"{name}.json") == data[name], "Stale static build")
    print(args.action, data["metadata"]["batch_id"], data["metadata"]["issue_count"])


if __name__ == "__main__":
    main()
