"""Replay public conversation signals. Participant keys are private to this call."""
from datetime import datetime, timedelta
import re

MAINTAINERS = {"OWNER", "MEMBER", "COLLABORATOR"}

# Do not treat quoted text, code examples or bots' templates as active claims.
def clean(text):
    text = re.sub(r"(?s)<!--.*?-->|(?:\x60{3}|~~~).*?(?:\x60{3}|~~~|$)|\x60[^\n\x60]*\x60", "", text)
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(">")).replace("’", "'").lower()


def event(kind, at, url):
    return {"type": kind, "at": at, "url": url}


def timeline(events, now):
    """Keep a short ordered list of links, never a name, message or inferred timestamp."""
    rows = []
    for e in events:
        if not e["at"] or not re.fullmatch(
            r"https://github\.com/[\w.-]+/[\w.-]+/(?:issues/\d+#issuecomment-\d+|pull/\d+)", e["url"] or ""
        ):
            continue
        try:
            stamp = datetime.fromisoformat(e["at"].replace("Z", "+00:00"))
        except ValueError:
            continue
        if stamp.tzinfo:
            rows.append((stamp, e))
    rows.sort(key=lambda x: x[0])
    if rows and rows[-1][1]["type"] in {"intent", "claim", "progress", "confirmed", "pr_open", "pr_draft"}:
        stamp, last = rows[-1]
        if now - stamp > timedelta(days=90):
            rows.append((stamp, event("silent", last["at"], last["url"])))
    return [e for _, e in rows[-8:]]


_RELEASE = re.compile(
    r"\b(?:unassigned @[\w-]+|up for grabs|open (?:to|for) (?:others|anyone)|"
    r"(?:anyone|someone else) (?:can|may) (?:take|work on)|reopened for contributions)\b|"
    r"已(?:取消分配|释放)|重新开放认领"
)
_CONFIRM = re.compile(
    r"\b(?:assigned (?:(?:this(?: issue)?|it) )?to @[\w-]+|assigned (?:(?:this(?: issue)?|it) to )?you|"
    r"you (?:can|may) (?:take (?:it|this)|work on (?:it|this))|it's yours)\b|已分配给|交给你了"
)
_HESITATION = re.compile(r"[?？]|\b(?:not|never|no longer|\w+n't|cannot)\b|暂不|并未|没有")
_WITHDRAW = re.compile(
    r"\b(?:unassign|step(?:ping)? down|no longer (?:able to )?work|"
    r"(?:i|we) (?:cannot|can't|won't|am unable to) (?:continue|work|finish)|"
    r"feel free to take over|(?:i|we) (?:ran out of|don't have) time)\b|退出任务|放弃认领|我.{0,6}没时间"
)
_CLAIM = re.compile(
    r"\b(?:assign (?:one|this(?: issue)?|it) to me|assign me|assign to me|can i be assigned|"
    r"please assign (?:this|it)|happy to be assigned)\b|(?:^|\s)/(?:assign|claim|take)\b|分配给我"
)
_PROGRESS = re.compile(
    r"\b(?:i|we)(?:'ve| have| already| just| now| am| are|'m)* "
    r"(?:started (?:to )?(?:work(?:ing)?|implementing|on|fixing)|"
    r"implemented(?! (?:a |another )(?:new )?attempt to (?:generate|reproduce) the error)|finished|"
    r"(?:currently )?working on(?! multiple (?:\w+ ){0,2}servers?\b| (?:a |the )?(?:gsoc|proposal|"
    r"reproducible example|reproducer|reproduction)\b)|got a (?:working )?(?:fix|implementation)|"
    r"a working implementation|opened (?:a |my )?pr|submitted (?:a |my )?pr|"
    r"will (?:send|open|submit) (?:a |my )?(?:patch|pull request|pr))\b|"
    r"(?:^|\n)\s*(?:already )?working on (?:it|this)\b|"
    r"\b(?:prepared a fix|a pull request will be submitted)\b|"
    r"我.{0,10}(?:在做|已(?:经)?.{0,8}(?:实现|完成|提交|修复)|正在(?:处理|开发|修改))"
)
_INTENT = re.compile(
    r"\b(?:i|we)(?:'d like to|'ll| want to| will| would like to| can| am going to|'d love to)? "
    r"(?:work on|(?:take|handle|fix|implement) (?:this|it)|claim|tackle|pick (?:up|this up)|give (?:it|this) a try|take a look)\b|"
    r"\b(?:can|may|could) i (?:work|take|try|pick|help|add|fix|implement|investigate)|"
    r"\b(?:taking|claiming) (?:this|it)\b|\b(?:i|we)(?:'d| would) be interested in (?:investigating|working|fixing)\b|"
    r"\b(?:i|we)(?:'d like to| would like to|'ll| will) (?:investigate|start by reproducing|address this)\b|"
    r"\b(?:i|we)(?:'d| would) (?:love|like) to (?:contribute|help)|"
    r"\b(?:i am|i'm) interested in (?:working|taking|contributing)|"
    r"\b(?:opened|submitted|created|raised) (?:a |my )?(?:pr|pull request)\b|"
    r"我来|我能做|我想参与|我.{0,4}(?:认领|接手|试试)|^认领"
)
_INQUIRY = re.compile(r"\b(?:is (?:anyone|someone) working on|is this (?:still )?(?:open|available|assigned))\b|有人.{0,4}(?:做|认领|接手)")
_STOP = re.compile(r"\b(?:not|no longer) accepting (?:contributions|pull requests|prs)\b|不再接受贡献")
_UNCERTAIN = re.compile(
    r"\b(?:can(?:no|'?)t reproduce|not reproducible|doesn't seem reproducible|not repro|good to close the bug|"
    r"(?:likely|already|possibly) (?:fixed|resolved|addressed))\b|无法复现|可能已修复"
)
_PARTIAL = re.compile(r"\b(?:partially (?:fixed|addressed|implemented)|partial fix|part [1-9] of #)\b|部分(?:实现|修复)")


_OFFER = re.compile(r"\bif (?:you|they|anyone)(?:\b|')|如果你|若你")


_DONE = re.compile(
    r"\b(?:this(?: one| issue| task| feature| bug)? (?:looks|seems|appears|is|was|has been)|"
    r"it (?:looks|seems|appears)) "
    r"(?:to be )?(?:already )?(?:done|implemented|resolved|fixed|addressed|completed)\b|"
    r"\b(?:implemented|fixed|resolved|addressed) (?:this|the issue) (?:in|via|with) (?:pr )?#\d+\b|"
    r"(?:这个问题|此任务|这个功能)(?:已经|已)(?:实现|解决|完成|修复)"
)
_MERGED = re.compile(r"\b(?:pr|pull request) #\d+ (?:got|was|has been|is) (?:already )?merged\b")


_CLOSE_CURRENT = re.compile(
    r"\b(?:worth closing(?: this(?: issue| one)?)?|close this(?: issue| one)?)\b"
    r"(?=$|[,.!;:]| (?:now|today|then|please|thanks|as (?:completed|resolved|fixed)|"
    r"since|because|so|after|given|with|already|too|for now|and|at this point)\b)"
)


def _reported_done(text):
    """A comment may report an unlinked fix. Ask for confirmation, never auto-close."""
    # Keep Markdown paragraphs separate from unrelated questions. Join soft
    # wraps first so neither a condition nor an inline quote is cut in half.
    paragraphs = re.split(r"\n\s*\n", text)
    text = "\n".join(" ".join(p.split()) for p in paragraphs)
    text = re.sub(r'"[^"]*"|“[^”]*”|(?<!\w)\x27[^\x27]*\x27(?!\w)', " ", text)
    merged = closing = False
    for sentence in re.split(r"(?<=[.!?。！？])\s*|\n", text):
        if _HESITATION.search(sentence) or re.search(
            r"\b(?:if|once|when|until|before|unless|unrelated|another issue|different issue|no need|no reason|too early|too soon|premature|avoid|refuse to)\b|"
            r"如果|假如|假设|若|一旦|是否|尚未|并非|还没|之前|以后|的话|了吗", sentence
        ):
            continue
        if _DONE.search(sentence):
            return True
        merged |= bool(_MERGED.search(sentence))
        closing |= bool(_CLOSE_CURRENT.search(sentence))
    return merged and closing


def _assignment(text):
    """A question or instruction in a different sentence cannot negate an assignment."""
    targets = []
    # Salutations often live on a separate line. Never transfer a named reply
    # to an earlier claimant just because the name was outside this sentence.
    message_names = set(re.findall(r"(?<!\w)@([\w-]+)", text))
    for sentence in re.split(r"(?<=[.!?。！？])\s*|\n", text):
        match = _CONFIRM.search(sentence)
        if not match or re.search(r"\bto (?:another|a different) (?:issue|task)\b", sentence):
            continue
        prefix = re.split("[,，;；]", sentence[:match.start()])[-1]
        if _HESITATION.search(prefix) or re.search("[?？]", sentence) or _OFFER.search(sentence):
            continue
        # Preserve an ambiguous multi-person assignment until the scope is clear.
        names = set(re.findall(r"(?<!\w)@([\w-]+)", sentence)) or message_names
        targets.append(next(iter(names)) if len(names) == 1 else None if not names else "?ambiguous")
    return targets


def replay(comments):
    confirmed, pending, active, history = {}, {}, set(), []
    stopped = uncertainty = released = None
    previous = None
    for idx, c in enumerate(sorted(comments, key=lambda c: c["created_at"])):
        user = c.get("user") or {}
        handle = (user.get("login") or "").lower()
        if user.get("type") == "Bot" or handle.endswith("[bot]"):
            continue
        text, url = clean(c["body"]), c["html_url"]
        who = handle or f"?{idx}"
        owner = c["author_association"] in MAINTAINERS
        assignment = _assignment(text) if owner else None
        release = _RELEASE.search(text)
        unquoted = _RELEASE.sub(" ", text)
        signal = next((name for name, pattern in (("withdraw", _WITHDRAW), ("progress", _PROGRESS),
                                                   ("claim", _CLAIM), ("intent", _INTENT))
                       if pattern.search(unquoted)), None)
        if owner and _STOP.search(text):
            stopped, signal = url, "resolution"
        elif assignment:
            for name in assignment:
                target = name or previous or f"?assigned{idx}"
                confirmed[target] = url
                pending.pop(target, None)
                active.add(target)
            if previous in confirmed:
                previous = None
            signal = "confirmed"
        elif owner and _CONFIRM.search(text) and (re.search("[?？]", text) or _OFFER.search(text)) and not signal:
            signal = "intent"
        elif not owner and _CONFIRM.search(text) and not signal:
            # A contributor may be reporting another person's assignment, not granting it.
            signal = "intent"
        elif release and not signal:
            if owner and not _HESITATION.search(text):
                targets = re.findall(r"(?<!\w)@([\w-]+)", release.group())
                if targets:
                    # Other names may be thanked, still active or on a different task.
                    target = targets[0]
                    confirmed.pop(target, None)
                    pending.pop(target, None)
                    active.discard(target)
                    if previous == target:
                        previous = None
                    if re.search(r"@[\w-]+ (?:is )?(?:still )?working on (?:it|this)\b", text):
                        pending[who] = url
                elif "@" in text:
                    # Ambiguous address or scope. Do not discard a prior claim.
                    pending[who] = url
                else:
                    confirmed.clear()
                    pending.clear()
                    active.clear()
                    stopped = uncertainty = previous = None
                released, signal = url, "release"
            else:
                signal = "intent"
        elif not signal and _INQUIRY.search(text):
            signal = "inquiry"

        # A report of completed work can coexist with a targeted release or
        # assignment. Apply the actual assignment change, then preserve doubt.
        if _UNCERTAIN.search(text) or _PARTIAL.search(text) or _reported_done(text):
            uncertainty = ("partial" if _PARTIAL.search(text) else "resolution", url)
            signal = signal or uncertainty[0]
        if signal in ("claim", "intent", "progress"):
            pending[who] = url
            active.add(who)
            previous = who
        elif signal == "withdraw":
            # An unrelated contributor's withdrawal cannot release a confirmed participant.
            if "user" not in c and len(confirmed) == 1:
                # Legacy input lacked authors entirely. Downgrade, never mark as available.
                confirmed.clear()
            confirmed.pop(who, None)
            active.discard(who)
            pending[who] = url
        if signal:
            history.append(event(signal, c["created_at"], url))

    if stopped:
        result = ("excluded", "维护者明确暂停接受贡献", stopped)
    elif confirmed:
        result = ("taken", "维护者在评论中确认了认领", list(confirmed.values())[-1])
    elif uncertainty:
        detail = "评论显示仅完成部分工作，请核实剩余范围" if uncertainty[0] == "partial" else "评论中有无法复现或疑似已修复的反馈，请先核实"
        result = ("confirm", detail, uncertainty[1])
    elif pending:
        result = ("confirm", "评论中有认领或退出信号，请核实最新进展", list(pending.values())[-1])
    elif released:
        result = ("clear", "维护者已重新开放认领", released)
    else:
        result = ("clear", "已查评论中未识别到认领信号", None)
    return result, history, active
