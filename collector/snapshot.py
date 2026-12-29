"""把公开 GitHub 数据变成可核查的任务；不落盘评论正文、凭据和身份。"""
from datetime import datetime, timedelta, timezone
import re

from .github import FetchError, Unavailable, discover, details
from .rules import evaluate


# 先去除字段周围的 HTML，再识别允许换行的分隔符和认证前缀。
# 从值开始整行隐藏，保留下一行的普通说明。
_SENSITIVE = re.compile(
    r"""(?i)\b(?:[\w-]*[_-])?(?:password|passwd|secret|token|authorization|"""
    r"""api[-_]?key|access[-_]?key|cookie|private[-_]?key)\b['"]?\s*[:=]\s*"""
    r"""(?:['"]?(?:bearer|basic|token)\s+)?[^\r\n]*"""
)


def public_text(text, limit):
    text = re.sub(r"(?is)<!--.*?-->|<[^>]*>", " ", text or "")
    text = _SENSITIVE.sub("[…]", text)
    text = re.sub(r"(?i)https?://\S+", " ", text)
    text = re.sub(r"(?i)\S*@\S+|(?:[a-z]:[\\/]|/home/|/Users/)\S+|[\w-]{36,}", "[…]", text)
    text = re.sub(r"(?i)\b(?:gh[pousr]_|github_pat_|sk-)\S+", "[…]", text)
    text = " ".join(text.split())
    return text[:limit].rstrip() + ("…" if len(text) > limit else "")


def excerpt(markdown):
    # 去除 Markdown 模板、代码及机器日志，保留简短的问题描述。
    body = re.sub(r"(?s)(?:```|~~~).*?(?:```|~~~|$)|<!--.*?-->", "", markdown)
    body = re.split(r"(?im)^#{1,6}\s+(?:(?:bug|feature) )?summary\s*$", body, maxsplit=1)[-1]
    task = re.split(r"(?im)^#{1,6}[ \t]+your task[ \t]*$", body, maxsplit=1)
    if len(task) == 2:
        body = re.split(r"(?im)^#{1,6}[ \t]+", task[1], maxsplit=1)[0]
    body = re.sub(r"(?m)^[ \t]*(?:\|.*|[-*_]{3,}|\d+[.)])[ \t]*$", " ", body)
    body = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", body)
    body = re.sub(r"(?im)^\s*(?:[-*] +\[.\]|#{1,6} |>|_?No response).*?$", "", body)
    body = re.sub(r"!?\[([^\]]+)\]\([^)]+\)", r"\1", body)
    return public_text(body.replace("`", "").replace("**", ""), 320)


def repository_info(repo, area, now, days_active):
    if (repo["visibility"] != "PUBLIC" or repo["isArchived"] or repo["isDisabled"]
            or not repo["pushedAt"]):
        raise Unavailable("仓库未通过公开与活跃校验。")
    pushed = datetime.fromisoformat(repo["pushedAt"].replace("Z", "+00:00"))
    if now - pushed > timedelta(days=days_active):
        raise Unavailable("仓库超过配置的活跃期限。")
    url = "https://github.com/" + repo["nameWithOwner"]
    guide = next((folder for key, folder in (("root", ""), ("docs", "docs/"), ("github", ".github/"))
                  if repo.get(key) and repo[key]["__typename"] == "Blob"), None)
    return {
        "id": repo["id"], "full_name": repo["nameWithOwner"], "url": url,
        "last_maintained_at": None, "maintenance_url": None, "refresh_status": "ok",
        "description": public_text(repo["description"], 220), "area": area,
        "language": (repo["primaryLanguage"] or {}).get("name", "未知"),
        "stars": repo["stargazerCount"], "pushed_at": repo["pushedAt"],
        "contributing_url": f"{url}/blob/{repo['defaultBranchRef']['name']}/{guide}CONTRIBUTING.md"
        if guide is not None else None,
    }


def inspect_node(node, repo, checked_at):
    source = node["repository"]
    if (source["id"] != repo["id"] or source["visibility"] != "PUBLIC"
            or source["isArchived"] or source["isDisabled"]):
        raise Unavailable("仓库状态变更。")
    gaps = []

    def records(key, name):
        conn = node.get(key)
        entries = [e for e in (conn or {}).get("nodes", []) if e]
        if not conn or len(entries) != conn["totalCount"]:
            gaps.append(name + "未查完")
        return entries

    assignees = (node.get("assignees") or {}).get("totalCount")
    labels = records("labels", "标签")
    issue = {
        "state": node["state"].lower(), "locked": node["locked"],
        "updated_at": node["updatedAt"],
        "title": public_text(node["title"], 500), "labels": labels,
        "html_url": f"{repo['url']}/issues/{node['number']}", "assignees": assignees,
    }
    comments = []
    for c in records("comments", "评论"):
        author = c["author"] or {}
        if (author.get("__typename") == "User" and c["authorAssociation"] in {"OWNER", "MEMBER", "COLLABORATOR"}
                and c["createdAt"] > (repo.get("last_maintained_at") or "")):
            repo["last_maintained_at"], repo["maintenance_url"] = c["createdAt"], c["url"]
        comments.append({
            "html_url": c["url"], "body": c["body"], "created_at": c["createdAt"],
            "author_association": c["authorAssociation"],
            "user": {"type": author.get("__typename")},
        })
    linked = {}

    def add(pr, direct):
        if not pr or not pr.get("repository") or pr["repository"]["visibility"] != "PUBLIC":
            gaps.append("关联 PR 未查完")
            return
        url = pr["url"]
        linked[url] = {
            "number": pr["number"], "html_url": url, "merged_at": pr["mergedAt"],
            "state": "open" if pr["state"] == "OPEN" else "closed",
            "direct": direct or linked.get(url, {}).get("direct", False), "draft": pr["isDraft"],
        }

    for pr in records("closedByPullRequestsReferences", "关联 PR"):
        add(pr, True)
    for event in records("timelineItems", "PR 时间线"):
        ref = event.get("source")
        if not ref:
            gaps.append("PR 引用来源未查完")
        elif ref["__typename"] == "PullRequest":
            add(ref, bool(event["willCloseTarget"]))
    if assignees is None:
        gaps.append("负责人未查完")
    signals = evaluate(issue, comments, list(linked.values()), gaps)
    # 仓库仍活跃不代表旧任务依旧适用。
    if signals["status"] == "recommended":
        last_update = datetime.fromisoformat(node["updatedAt"].replace("Z", "+00:00"))
        if datetime.fromisoformat(checked_at.replace("Z", "+00:00")) - last_update > timedelta(days=365):
            signals.update(status="confirm", reason="任务超过一年未更新，请先确认是否仍适用")
        elif re.search(r"\bnative speaker", node["body"], re.I):
            signals["reason"] += "。请先核对原文的母语要求"
    return {
        "id": node["id"], "repo_id": repo["id"], "number": node["number"],
        "title": issue["title"], "url": issue["html_url"],
        "excerpt": excerpt(node["body"]),
        "labels": [public_text(t["name"], 60) for t in labels],
        "updated_at": node["updatedAt"], "created_at": node["createdAt"],
        "comments_count": (node.get("comments") or {}).get("totalCount", 0),
        "stale_source": False,
        "has_repro": bool(re.search(r"(?i)steps to reproduce|reproducible example|test case|复现步骤|测试样例", node["body"])),
        "checked_at": checked_at, "complete": not gaps, **signals,
    }


def collect(config):
    if (not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", config["repository"])
            or not 1 <= config["pages_per_label"] <= 10
            or not 1 <= config["detail_limit"] <= 100
            or not config["labels"]):
        raise ValueError("无效的仓库、分页限制或标签设置。")
    raw, candidates, truncated = discover(config)
    now = datetime.now(timezone.utc)
    repo = repository_info(raw, config["area"], now, config["days_active"])
    selected = candidates[:config["detail_limit"]]
    issues = []
    for node in details([c["id"] for c in selected]):
        if node["state"] != "OPEN" or node["locked"]:
            continue
        if not any(t["name"].casefold() in config["labels"] for t in node["labels"]["nodes"] if t):
            continue
        checked = inspect_node(node, repo, now.isoformat(timespec="seconds"))
        if checked["status"] != "excluded":
            issues.append(checked)
    scope = {
        "candidate_count": len(candidates), "detail_limit": config["detail_limit"],
        "truncated_labels": truncated, "selected_count": len(selected),
        "checked_count": sum(i["complete"] for i in issues), "label_count": len(config["labels"]),
    }
    return repo, issues, scope
