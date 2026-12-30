"""构建同批次的公开快照。每次复查候选，包括正文未变化但 PR 已变化的任务。"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import re
from uuid import uuid4

from scripts.snapshot import validate_evidence

from .github import FetchError, Unavailable
from .snapshot import RepoScan, collect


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
                or item["status"] not in {"recommended", "taken", "confirm", "excluded"}):
            raise ValueError("快照校验失败")
        validate_evidence(item)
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
    names = list(config["repositories"])
    budget = config.get("daily_budget", 500)
    per_repo = config.get("max_details_per_repo", 30)
    step = config.get("batch_size", 5)
    if not names or budget < len(names) or not 1 <= per_repo <= 100 or not 1 <= step <= 100:
        raise ValueError("核查预算必须覆盖所有仓库，且单仓上限与递补批次须在 1 至 100 之间。")
    results = {}

    def fetch(task):
        name, limit = task
        try:
            if name in results:
                return results[name].advance(limit)
            cfg = dict(config, repository=name, area=config["repositories"][name], detail_limit=limit)
            return collect(cfg)
        except (FetchError, KeyError, ValueError, TypeError) as exc:
            print(name, type(exc).__name__, flush=True)
            return exc

    # 每仓先取一批。首批未用完的名额回到共享预算，失败按已预留名额计费。
    plan = {name: min(per_repo, budget // len(names),
                      config.get("detail_overrides", {}).get(name, config["detail_limit"]))
            for name in names}
    with ThreadPoolExecutor(max_workers=3) as pool:
        results.update(zip(plan, pool.map(fetch, plan.items())))
        for name, result in results.items():
            budget -= result.scope["selected_count"] if isinstance(result, RepoScan) else plan[name]
        while budget > 0:
            # 先补技术任务少的仓库；每轮每仓最多一次。先分配再并发，顺序与网速无关。
            queue = [n for n in names if isinstance(results[n], RepoScan) and results[n].remaining(config) > 0]
            if not queue:
                break
            queue.sort(key=lambda n: (results[n].practice_count, results[n].scope["selected_count"]))
            plan = {}
            for name in queue:
                count = min(step, results[name].remaining(config), budget)
                plan[name] = count
                budget -= count
                if not budget:
                    break
            results.update(zip(plan, pool.map(fetch, plan.items())))
    return combine(results, previous, source)
