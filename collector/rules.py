"""从一次公开核查提取参与信号。原始评论与用户名不进入返回结果。"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from .events import MAINTAINERS, replay, timeline
from .related import scan
from .work import TECHNICAL, group_key, work_kind

__all__ = ["TECHNICAL", "evaluate", "work_kind"]

_BEGINNER = (
    "first-timers-only", "good first issue", "good-first-issue", "beginner",
    "beginner-friendly", "starter", "easy", "low-hanging-fruit",
)
_KINDS = (
    ("文档", r"\b(?:doc|docs|documentation|readme)\b|文档"),
    ("测试", r"\b(?:tests?|testing|pytest|unit tests?)\b|测试"),
    ("示例", r"\b(?:examples?|samples?)\b|示例"),
    ("Bug", r"\b(?:bug|bugfix|regression|fix)\b|缺陷|修复"),
    ("增强", r"\b(?:enhancement|feature|improvement|refactor)\b|增强|改进"),
)


def _classify(issue):
    labels = {label["name"].strip().lower() for label in issue["labels"]}
    kind = "其他"
    for text in (" ".join(sorted(labels)), issue["title"]):
        match = next((name for name, pattern in _KINDS if re.search(pattern, text, re.I)), None)
        if match:
            kind = match
            break
    beginner = next((label for label in _BEGINNER if label in labels), None)
    if labels & {"advanced", "hard", "expert"}:
        return kind, "进阶", "仓库标记为进阶或高难度"
    if beginner:
        level = "首次贡献" if beginner == "first-timers-only" else "入门"
        return kind, level, f"仓库标签 {beginner}"
    return kind, "暂未判断", "没有明确的入门标签"


def _confirmed_fix(issue, comments, pulls):
    """仅合并无法证明问题解决。只认同仓库、维护者明确确认的完整修复。"""
    prefix = issue["html_url"].split("/issues/")[0] + "/pull/"
    fixes = {str(pr["number"]) for pr in pulls if pr["merged_at"] and pr["direct"]
             and pr["html_url"] == prefix + str(pr["number"])}
    for c in comments:
        if c["author_association"] not in MAINTAINERS or (c.get("user") or {}).get("type") == "Bot":
            continue
        match = re.fullmatch(r"\s*(?:this (?:issue|bug) (?:is|was) (?:fully |completely )?"
                             r"(?:fixed|resolved) (?:by|in)|本问题已完整修复于)\s*#(\d+)[.!。]?\s*",
                             c["body"], re.I)
        # 重新开放会改变 Issue 更新时间；不能用旧回复取消新任务。
        if match and match[1] in fixes and c["created_at"] >= issue.get("updated_at", ""):
            return "excluded", "维护者明确确认已合并的 PR 完整修复此问题", c["html_url"]
    return None


def _check(key, signal, gap):
    kind, detail, url = signal
    state = "clear" if kind == "clear" else "found"
    if gap:
        if state == "clear":
            state, detail = "unknown", gap
        else:
            detail += f"。{gap}"
    result = {"key": key, "state": state, "detail": detail}
    if url:
        result["url"] = url
    return result


def evaluate(issue, comments, pulls, gaps, *, recent_prs=(), checked_at=None, now=None):
    """默认核查当前 API 结果。重评旧记录可传入带时区的核查时刻和当前时刻。"""
    gaps = list(gaps)
    if checked_at is not None:
        stamp = datetime.fromisoformat(checked_at.replace("Z", "+00:00"))
        if (now or datetime.now(timezone.utc)) - stamp > timedelta(hours=36):
            gaps.append("核查已超过 36 小时，请重新确认")
    kind, difficulty, basis = _classify(issue)
    if issue.get("assignees"):
        assignment = ("taken", "GitHub 已分配负责人", issue["html_url"])
    else:
        assignment = ("clear", "未发现已分配的负责人", issue["html_url"])
        if issue.get("assignees") is None:
            gaps.append("负责人未查完")

    work = work_kind(issue["title"], issue["labels"], issue.get("body") or "")
    claim, history, active = replay(comments)
    claim = _confirmed_fix(issue, comments, pulls) or claim
    pull, pr_history = scan(issue, pulls, recent_prs, active)
    events = timeline(history + pr_history, now or datetime.now(timezone.utc))
    checks = []
    for key, signal, pattern in (
        ("assignee", assignment, "负责人|指派"),
        ("comments", claim, "评论|留言"),
        ("pr", pull, "PR|时间线|拉取请求"),
    ):
        gap = next((s for s in gaps if re.search(pattern, s, re.I)), "")
        checks.append(_check(key, signal, gap))

    # 不完整只降低可推荐性，不抹掉更强的关闭或占用事实。
    if issue.get("archived"):
        status, reason = "excluded", "仓库已归档"
    elif issue.get("state") == "closed":
        status, reason = "excluded", "Issue 已关闭"
    elif issue.get("locked"):
        status, reason = "excluded", "讨论已锁定"
    elif claim[0] == "excluded":
        status, reason = claim[:2]
    elif taken := next((s for s in (assignment, claim, pull) if s[0] == "taken"), None):
        status, reason = taken[:2]
    elif issue.get("state") != "open" or issue.get("locked") is not False:
        status, reason = "confirm", "Issue 开放或锁定状态未确认"
    elif gaps:
        status, reason = "confirm", gaps[0]
    elif claim[0] == "confirm" or pull[0] == "confirm":
        status, reason = claim[:2] if claim[0] == "confirm" else pull[:2]
    elif any(re.search(r"\b(?:developing|in progress|in review)\b", t["name"], re.I)
             for t in issue["labels"]):
        status, reason = "confirm", "仓库标签显示正在开发或审查，请先确认进度"
    elif any(t["name"].casefold() == "waiting for: demand" for t in issue["labels"]):
        status, reason = "confirm", "等待需求确认，请先咨询维护者"
    elif any(re.search(r"\b(?:needs[- ](?:triage|design)|bot-needs-human|blocked|on hold)\b", t["name"], re.I)
             for t in issue["labels"]):
        status, reason = "confirm", "仓库尚待分诊或设计确认，请先询问维护者"
    elif difficulty not in ("首次贡献", "入门"):
        status, reason = "confirm", f"{basis}，请先确认任务难度"
    else:
        status, reason = "recommended", "有新人标签，未发现负责人、认领信号或进行中的关联 PR"
    if gaps and status in ("excluded", "taken"):
        reason += f"。{gaps[0]}"
    return {"status": status, "reason": reason, "checks": checks,
            "kind": kind, "difficulty": difficulty, "difficulty_reason": basis,
            "work_type": work, "template_key": group_key(work, issue["title"]), "events": events}
