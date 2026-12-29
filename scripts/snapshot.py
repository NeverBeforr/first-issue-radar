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
                 "stale_source has_repro checked_at complete status reason checks kind difficulty difficulty_reason".split())
REPO_KEYS = set("id full_name url last_maintained_at maintenance_url refresh_status description area "
                "language stars pushed_at contributing_url source candidate_count truncated_labels "
                "issue_count recommended_count".split())
CHECK_KEYS = {"key", "state", "detail", "url"}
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
        require(set(i) <= ISSUE_KEYS and i["url"] == f"{owners[i['repo_id']]}/issues/{i['number']}", "Bad issue")
        require({c["key"] for c in i["checks"]} == {"assignee","comments","pr"}, "Missing signals")
        require(all(set(c) <= CHECK_KEYS for c in i["checks"]), "Unapproved evidence field")
        if i["status"] == "recommended":
            require(i["complete"] and not i.get("stale_source")
                    and all(c["state"] != "unknown" for c in i["checks"]), "Unsafe recommendation")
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
