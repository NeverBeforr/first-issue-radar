"""Conservative, repository-local cross-check of recent pull requests."""
import re

from .events import clean, event


def _reference(text, name, number):
    # A bare #42 is only valid in the same repository, never in another/repo#42.
    target = rf"(?:https://github\.com/{name}/issues/|{name}#|#){number}(?![\w/])"
    relation = None
    for line in clean(text).splitlines():
        found = re.search(rf"(?<![\w./-]){target}", line)
        if not found:
            continue
        if re.search(r"\b(?:part(?: [0-9]+)? of|partial(?:ly)?(?: fix(?:es)?(?: for)?)?|contributes? to|work towards)"
                     r"[:\s]*$", line[:found.start()]):
            return "partial"
        if re.fullmatch(r"\s*(?:[-*]\s*)?(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?)[:\s]+",
                        line[:found.start()]) and "?" not in line:
            relation = "pr_open"
        elif not relation:
            relation = "pr_reference"
    return relation


_STOP = {"issue", "request", "with", "this", "from", "that", "when", "into", "does", "after", "support",
         "update", "should", "implement", "using", "first", "good", "feature", "problem", "please"}
_IDENTIFIER = re.compile(r"\b(?:[a-zA-Z]\w*_\w+|[a-z]\w*[A-Z]\w+|\w+(?=\())\b")
_PATH = re.compile(r"(?<![:/])\b(?:[\w.-]+/)+[\w.-]+\.\w{1,7}\b")
_ERROR = re.compile(r"\b\w+(?:Error|Exception)\b")


def _features(title, body):
    # A path or identifier in the title must not count twice as an independent match.
    prose = _IDENTIFIER.sub(" ", _ERROR.sub(" ", _PATH.sub(" ", title)))
    terms = set(re.findall(r"[a-z]{4,}", prose.lower())) - _STOP
    context = title + " " + body[:8000]
    paths = set(_PATH.findall(context))
    words = _PATH.sub(" ", context)
    errors = set(_ERROR.findall(words))
    ids = {x for x in _IDENTIFIER.findall(words) if len(x) > 5} - errors
    return terms, paths, ids, errors


def _similar(issue_features, pr, active):
    # Do not attach template siblings whose own closing reference points elsewhere.
    if re.search(r"\b(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?)[:\s]+(?:[\w.-]+/[\w.-]+)?#\d+\b",
                 clean(pr["title"] + "\n" + (pr.get("body") or ""))):
        return False
    a, b, c, d = issue_features
    paths = " ".join(f["path"] for f in (pr.get("files") or {}).get("nodes", []) if f)
    x, y, z, w = _features(pr["title"], paths + " " + (pr.get("body") or ""))
    title = len(a & x) >= 3 and len(a & x) / len(a | x) >= 0.55
    login = ((pr.get("author") or {}).get("login") or "").lower()
    # Two unrelated issues can share a template, exception and contributor.
    # Require a specific title or path, and a separate piece of evidence.
    common_path = bool(b & y)
    return ((title and (common_path or bool(c & z) or bool(d & w) or login in active))
            or (common_path and bool(c & z) and bool(a & x)))


def scan(issue, pulls, recent, active):
    """Explicit PR links beat all heuristics. Two weak clues only suggest confirmation."""
    group = {pr["html_url"]: dict(pr) for pr in pulls}
    # An explicit cross-reference can be older than the open PR search window.
    # Its public description still provides scope even when that window is full.
    if issue.get("repo") and issue.get("number"):
        for pr in group.values():
            if pr["direct"] or pr["state"] != "open" or not pr["html_url"].startswith(
                "https://github.com/" + issue["repo"] + "/pull/"
            ):
                continue
            text = (pr.get("title") or "") + "\n" + (pr.get("body") or "")
            if _reference(text, re.escape(issue["repo"].lower()), issue["number"]) == "partial":
                pr["relation"] = "partial"
    if recent and issue.get("repo") and issue.get("number"):
        repo = issue["repo"]
        features = _features(issue["title"], issue.get("body") or "")
        for pr in recent:
            url = pr["url"]
            if pr["state"] != "OPEN" or url != f"https://github.com/{repo}/pull/{pr['number']}":
                continue
            known = group.get(url)
            if known and known["direct"]:
                continue
            reason = _reference(pr["title"] + "\n" + (pr.get("body") or ""),
                                re.escape(repo.lower()), issue["number"])
            if not reason:
                if known or not _similar(features, pr, active):
                    continue
                reason = "pr_possible"
            group[url] = {"number": pr["number"], "state": "open", "html_url": url, "draft": pr["isDraft"],
                          "direct": reason == "pr_open", "relation": reason, "merged_at": None,
                          "updated_at": pr.get("updatedAt")}

    outcome = []
    history = []
    for pr in group.values():
        num, url = pr["number"], pr["html_url"]
        if pr["direct"] and pr["state"] == "open":
            kind = "pr_draft" if pr["draft"] else "pr_open"
            draft = "草稿 " if pr["draft"] else ""
            outcome.append((0, "taken", f"已有{draft}PR #{num} 正在处理", url))
        elif pr["state"] == "open":
            kind = pr.get("relation", "pr_reference")
            note = {"pr_possible": "可能在处理同一任务，请核实", "partial": "只涉及部分工作，请核实剩余范围"}
            outcome.append((1, "confirm", f"PR #{num} " + note.get(kind, "提及此任务，关联程度待确认"), url))
        elif pr["merged_at"]:
            kind = "pr_merged"
            outcome.append((2, "confirm", f"PR #{num} 已合并，覆盖范围待确认", url))
        else:
            kind = "pr_closed"
            outcome.append((3, "clear", "相关 PR 已关闭且未合并", url))
        history.append(event(kind, pr.get("updated_at") or pr["merged_at"], url))
    best = min(outcome, key=lambda row: row[0])[1:] if outcome else ("clear", "未发现关联的开放 PR", None)
    return best, history
