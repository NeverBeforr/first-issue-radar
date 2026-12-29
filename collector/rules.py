"""从一次公开核查提取参与信号。原始评论与用户名不进入返回结果。"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

_MAINTAINERS = {"OWNER", "MEMBER", "COLLABORATOR"}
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

# 仅识别明确的维护者表态；个人意向、请求和未确认的退出需要人工复核。
_RELEASE = re.compile(
    r"\b(?:unassigned|up for grabs|open (?:to|for) (?:others|anyone)|"
    r"(?:anyone|someone else) (?:can|may) (?:take|work on))\b|已(?:取消分配|释放)|重新开放认领", re.I
)
_CONFIRM = re.compile(
    r"\b(?:assigned (?:this )?to @[\w-]+|assigned (?:this to )?you|"
    r"you (?:can|may) (?:take (?:it|this)|work on (?:it|this))|it['’]s yours)\b|已分配给|交给你了", re.I
)
_HESITATION = re.compile(r"[?？]|\b(?:not|never|isn['’]t|no longer|can['’]t|cannot)\b|暂不|并未", re.I)
_WITHDRAW = re.compile(r"\b(?:unassign|step(?:ping)? down|no longer (?:able to )?work)\b|退出任务|放弃认领", re.I)
_INTENT = re.compile(
    r"\b(?:assign (?:one|this|it) to me|work on (?:an|the) issue)\b|"
    r"\b(?:assign(?:ed)? (?:me|this|it)|assign to me|working on (?:this|it)|"
    r"(?:i|we)(?:['’]d like to|['’]ll| want to| will| would like to| can| am going to)? "
    r"(?:work on|take|claim|tackle|handle|fix|pick up|implement) (?:this|it)|"
    r"(?:can|may|could) i (?:work|take|try|pick|help|be assigned)|"
    r"(?:opened|submitted|created|raised) (?:a |my )?(?:pr|pull request)|"
    r"(?:i|we)['’]ll (?:give (?:it|this) a try|take a look)|"
    r"(?:i|we)['’]d (?:love|like) to (?:contribute|help)|"
    r"(?:i am|i['’]m) interested in (?:working|taking|contributing))\b|"
    r"(?:^|\s)/(?:assign|unassign|claim|take)\b|认领|我来|分配给我|我能做|我想参与", re.I
)
_STOP = re.compile(r"\b(?:not|no longer) accepting (?:contributions|pull requests|prs)\b|不再接受贡献", re.I)
_UNCERTAIN = re.compile(
    r"\b(?:can(?:no|['’])t reproduce|not reproducible|doesn['’]t seem reproducible|"
    r"(?:likely|already|possibly) (?:fixed|resolved))\b|无法复现|可能已修复", re.I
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


def _comment_signal(comments):
    confirmed = pending = released = uncertainty = None
    for comment in sorted(comments, key=lambda c: c["created_at"]):
        if (comment.get("user") or {}).get("type") == "Bot":
            continue
        # 忽略引用块，避免把维护者引用别人的认领当成确认。
        text = "\n".join(line for line in comment["body"].splitlines() if not line.lstrip().startswith(">"))
        url = comment["html_url"]
        owner = comment["author_association"] in _MAINTAINERS
        if owner and _STOP.search(text):
            return "excluded", "维护者明确暂停接受贡献", url
        if _UNCERTAIN.search(text):
            uncertainty = url
        release = _RELEASE.search(text)
        if release and _INTENT.search(_RELEASE.sub(" ", text)):
            # “保持未指派”可以与明确的参与意向同时出现，不能据此清空认领。
            pending = url
        elif release or _CONFIRM.search(text):
            if not owner or _HESITATION.search(text):
                pending = url
            elif _CONFIRM.search(text):
                confirmed = url
            else:
                confirmed = pending = None
                released = url
        elif _WITHDRAW.search(text):
            # 尚无正式释放证据。若仍有负责人或处理中的 PR，状态仍为有人参与。
            confirmed, pending = None, url
        elif _INTENT.search(text):
            pending = url
    if confirmed:
        return "taken", "维护者在评论中确认了认领", confirmed
    if uncertainty:
        return "confirm", "评论中有无法复现或疑似已修复的反馈，请先核实", uncertainty
    if pending:
        return "confirm", "评论中有认领或退出信号，请核实最新进展", pending
    if released:
        return "clear", "维护者已重新开放认领", released
    return "clear", "已查评论中未识别到认领信号", None


def _pr_signal(pulls):
    for pr in pulls:
        if pr["direct"] and pr["state"] == "open":
            draft = "草稿 " if pr["draft"] else ""
            return "taken", f"已有{draft}PR #{pr['number']} 正在处理", pr["html_url"]
    for pr in pulls:
        if pr["merged_at"]:
            return "confirm", f"PR #{pr['number']} 已合并，覆盖范围待确认", pr["html_url"]
        if pr["state"] == "open":
            return "confirm", f"PR #{pr['number']} 提及此任务，关联程度待确认", pr["html_url"]
    if pulls:
        return "clear", "相关 PR 已关闭且未合并", pulls[0]["html_url"]
    return "clear", "未发现关联的开放 PR", None


def _confirmed_fix(issue, comments, pulls):
    """仅合并无法证明问题解决。只认同仓库、维护者明确确认的完整修复。"""
    prefix = issue["html_url"].split("/issues/")[0] + "/pull/"
    fixes = {str(pr["number"]) for pr in pulls if pr["merged_at"] and pr["direct"]
             and pr["html_url"] == prefix + str(pr["number"])}
    for c in comments:
        if c["author_association"] not in _MAINTAINERS or (c.get("user") or {}).get("type") == "Bot":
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


def evaluate(issue, comments, pulls, gaps, *, checked_at=None, now=None):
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

    claim = _confirmed_fix(issue, comments, pulls) or _comment_signal(comments)
    pull = _pr_signal(pulls)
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
    elif difficulty not in ("首次贡献", "入门"):
        status, reason = "confirm", f"{basis}，请先确认任务难度"
    else:
        status, reason = "recommended", "有新人标签，未发现负责人、认领信号或进行中的关联 PR"
    if gaps and status in ("excluded", "taken"):
        reason += f"。{gaps[0]}"
    return {"status": status, "reason": reason, "checks": checks,
            "kind": kind, "difficulty": difficulty, "difficulty_reason": basis}
