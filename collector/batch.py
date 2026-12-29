"""构建同批次的公开快照。每次复查候选，包括正文未变化但 PR 已变化的任务。"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import re
from uuid import uuid4

from .github import FetchError, Unavailable
from .snapshot import collect


def _url(address):
    return not address or re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/[^\s?]*", address)


def validate(data):
    meta = data["metadata.json"]
    issue_file = data["issues.json"]
    repo_file = data["repositories.json"]
    if (not meta["batch_id"] or issue_file["batch_id"] != meta["batch_id"]
            or repo_file["batch_id"] != meta["batch_id"]):
        raise ValueError("跨批次文件")
    issues = issue_file["items"]
    repos = {r["id"]: r for r in repo_file["items"]}
    if (not issues or len(issues) != meta["issue_count"] or not meta["checked_count"]
            or meta["counts"] != dict(Counter(i["status"] for i in issues))
            or len(repos) != len(repo_file["items"])
            or sum(i["complete"] for i in issues) != meta["checked_count"]
            or len({i["id"] for i in issues}) != len(issues)
            or len({(i["repo_id"], i["number"]) for i in issues}) != len(issues)):
        raise ValueError("重复、缺失或未核查的记录")
    totals = Counter(i["repo_id"] for i in issues)
    greens = Counter(i["repo_id"] for i in issues if i["status"] == "recommended")
    for key, r in repos.items():
        if (not re.fullmatch(r"[\w-]+/[\w.-]+", r["full_name"])
                or r["url"] != f"https://github.com/{r['full_name']}"
                or not _url(r.get("contributing_url")) or not _url(r.get("maintenance_url"))
                or r["issue_count"] != totals[key] or r["recommended_count"] != greens[key]):
            raise ValueError("仓库统计或链接不一致")
    for item in issues:
        r = repos[item["repo_id"]]
        if (not item["title"] or item["url"] != f"{r['url']}/issues/{item['number']}"
                or len(item["checks"]) != 3 or any(not _url(x.get("url")) for x in item["checks"])
                or {x["key"] for x in item["checks"]} != {"assignee", "comments", "pr"}
                or item["status"] not in {"recommended", "taken", "confirm", "excluded"}
                or item["status"] == "recommended" and (not item["complete"]
                    or item.get("stale_source") or any(c["state"] == "unknown" for c in item["checks"]))):
            raise ValueError("快照校验失败")
    return data


def combine(results, previous=None, restored_from="cold"):
    issues, repos, failed, skipped, stale, truncated = [], [], [], [], [], set()
    previous = previous or {}
    candidates = selected = 0
    for name, result in results.items():
        if isinstance(result, Unavailable):
            skipped.append(name)
            continue
        if isinstance(result, Exception):
            failed.append(name)
            if name not in previous:
                continue
            repo, old = previous[name]
            repo = dict(repo, refresh_status="stale")
            stale.append(name)
            rows = []
            for i in old:
                entry = dict(i, stale_source=True, complete=False)
                if i["status"] == "recommended":
                    entry.update(status="confirm", reason="本次仓库更新失败，请前往原文核实")
                rows.append(entry)
        else:
            repo, rows, scope = result
            repo = dict(repo, refresh_status="ok", source=name,
                        candidate_count=scope.get("candidate_count", len(rows)),
                        truncated_labels=scope.get("truncated_labels", []))
            candidates += repo["candidate_count"]
            selected += scope.get("selected_count", len(rows))
            truncated.update(repo["truncated_labels"])
        repos.append(dict(repo, issue_count=len(rows),
                          recommended_count=sum(i["status"] == "recommended" for i in rows)))
        issues.extend(rows)

    total = len(results)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    batch = uuid4().hex
    current = {i["id"] for i in issues}
    old_ids = {i["id"] for _, rows in previous.values() for i in rows}
    complete = sum(i["complete"] for i in issues)
    metadata = {
        "schema_version": 2, "batch_id": batch, "generated_at": stamp, "last_success_at": stamp,
        "ttl_hours": 36, "issue_count": len(issues), "checked_count": complete,
        "candidate_count": candidates, "selected_count": selected,
        "configured_repos": total, "repository_count": len(repos),
        "successful_repos": total - len(skipped) - len(failed),
        "failed_repos": len(failed), "stale_repos": len(stale), "skipped_repos": len(skipped),
        "counts": dict(Counter(i["status"] for i in issues)),
        "truncated_labels": sorted(truncated),
        "partial": bool(failed or skipped or truncated or complete < len(issues) or candidates > selected),
        "restored_from": restored_from, "new_count": len(current - old_ids),
        "retained_count": len(current & old_ids), "removed_count": len(old_ids - current),
    }
    return validate({
        "issues.json": {"batch_id": batch, "items": issues},
        "repositories.json": {"batch_id": batch, "items": repos},
        "metadata.json": metadata,
    })


def refresh(config, previous, source):
    def fetch(name):
        cfg = dict(config, repository=name, area=config["repositories"][name],
                   detail_limit=config.get("detail_overrides", {}).get(name, config["detail_limit"]))
        try:
            return collect(cfg)
        except (FetchError, KeyError, ValueError, TypeError) as exc:
            print(name, type(exc).__name__, flush=True)
            return exc

    names = list(config["repositories"])
    with ThreadPoolExecutor(max_workers=3) as pool:
        return combine(dict(zip(names, pool.map(fetch, names))), previous, source)
