"""Classify the deliverable, independently of issue labels such as bug/feature."""
from hashlib import sha256
import re

TECHNICAL = frozenset({"code", "test", "tooling"})
_CONTENT = re.compile(
    r"\b(?:missing translations?|translat(?:e|ing) .{0,60}\b(?:to|into) |"
    r"(?:add|update|fix|complete|improve) (?:\w+ ){0,4}translations?|locali[sz]e .{1,60}|"
    r"typo(?:s)?|spelling|grammar mistakes?)\b|翻译|错别字", re.I
)
_ENTRY = re.compile(
    r"\badd (?:a )?(?:new )?(?:learner mistake|community note|example sentence|"
    r"etiquette tip|dialect entry|japanese (?:idiom|proverb|grammar|word)|"
    r"(?:video game|anime) quote|grammar point|theme(?=:)|kanji|vocabulary entry)\b", re.I
)
_TEST = re.compile(
    r"\b(?:tests?|testing|pytest|testcases?|test[_-]coverage|test[_-]suite|"
    r"fixtures?|unittests?|doctests?|regression coverage)\b|测试", re.I
)
_MANUAL = re.compile(
    r"\b(?:try|run|install|test)\b.{0,100}\band report\b|"
    r"\b(?:try|run|test)\b.{0,100}\b(?:on a real machine|in a (?:live|real) session)\b|"
    r"\b(?:manual (?:QA|test(?:ing)?)|user testing|first-test feedback)\b|手动测试|试用反馈", re.I
)
_TOOL = re.compile(
    r"\b(?:github actions?|workflows?\.ya?ml|ci(?:/cd)?|build system|dockerfile|docker compose|"
    r"packaging|pre-commit|release pipeline|lint(?:er|ing)?|dependency update|build (?:script|pipeline)|codecov|"
    r"config(?:uration)? (?:file|option|lexicon))\b|构建|持续集成|工程配置", re.I
)
_DOC = re.compile(
    r"\b(?:docs?|readme|docstrings?|documentation|document|tutorials?|changelog|quickstart|"
    r"contributing\.md|developer guide|write (?:a )?guide|instructions (?:for|on)|guide(?=:))\b|文档", re.I
)
_CODE = re.compile(
    r"\b(?:bugs?|bugfix|regression|enhancement|refactor(?:ing)?|performance|crash(?:es|ing)?|"
    r"implement|optimi[sz]e|exception|fails?|support for|(?:add|improve) support|"
    r"add (?:a |an )?(?:command|method|function|option|flag|parameter|attribute|api|endpoint|"
    r"handler|component|button|filter|validation|validator|property|argument|shortcut|parser)|"
    r"example (?:app|program|script|code)|(?:working|runnable) example)\b|"
    r"^(?:fix|feat|perf)(?:\([^)]{1,40}\))?!?:\s|"
    r"\b[\w.-]+\.(?:py|tsx?|jsx?|go|rs|java|cpp|php|vue)\b|重构|代码实现|新增接口|示例程序", re.I
)


def work_kind(title, labels=(), body=""):
    """Cheap during discovery; refine from actual task instructions during verification."""
    tags = " ".join(t if isinstance(t, str) else t["name"] for t in labels)
    headline = title[:600]
    instructions = body[:2600]
    if re.search(r"\b(?:write a source-validation note|defer implementation until)\b", instructions, re.I):
        return "docs"
    if _CONTENT.search(headline) or _ENTRY.search(headline) or re.search(
        r"\b(?:no coding (?:is )?required|no code changes|do not change what the form does|content.only)\b|无需编程", instructions, re.I
    ):
        return "content"
    if _DOC.search(headline) and not re.search(r"\b(?:doctests?|runnable example)\b", headline, re.I):
        return "docs"
    if _MANUAL.search(headline):
        return "unknown"
    if re.search(r"^(?:feat|fix)\(cli\): (?:add|support) --", headline, re.I):
        return "code"
    if re.match(r"feat\(rules\): detect ", headline, re.I):
        return "code"
    if _TOOL.search(headline):
        return "tooling"
    if re.search(r"\b(?:read|used) only by tests\b", headline, re.I) and re.search("refactor", tags, re.I):
        return "code"
    if _TEST.search(headline):
        return "test"
    if re.search(r"\b(?:refactor|implement|optimi[sz]e)\b", headline, re.I):
        return "code"
    if re.search(r"\b(?:translation|translations|localization|i18n|l10n|content only)\b", tags, re.I):
        return "content"
    if _DOC.search(tags) and not re.search(r"\b(?:runnable|working) example\b", headline, re.I):
        return "docs"
    if _TOOL.search(tags):
        return "tooling"
    if _TEST.search(tags):
        return "test"
    if re.search(r"\b(?:add|write|port) (?:\w+ ){0,3}tests?\b", instructions, re.I) and (
        "--help" in headline or not (_CODE.search(headline) or _CODE.search(tags))
    ):
        return "test"
    if _CODE.search(headline) or _CODE.search(tags):
        return "code"
    if re.search(r"\bFile: [\w./-]+\.(?:py|tsx?|jsx?|go|rs|java|cpp|php|vue)\b", instructions, re.I) or re.search(
        r"\b(?:implement|refactor|modify the (?:function|class|method)|fix the (?:bug|logic))\b", instructions, re.I
    ):
        return "code"
    return "unknown"


def group_key(work_type, title):
    """Opaque local template identifier. Only group *within* one repository."""
    if work_type == "test" and re.match(r"test: cover \S+ in ", title, re.I):
        key = "cover-single-function"
    elif work_type == "code" and re.match(r"feat\(rules\): detect ", title, re.I):
        key = "detection-rule"
    elif work_type not in ("content", "docs"):
        return None
    elif re.search(r"public registries:", title, re.I):
        key = "registry-note"
    elif re.search(r"missing translations? for\b", title, re.I):
        key = "translations"
    elif _ENTRY.search(title) or (work_type == "content" and re.search(r"\badd new .+\(good-first-issue\)", title, re.I)):
        key = "guided-entry"
    else:
        key = re.sub(r"\b\d+\b", "#", title.casefold())
        key = re.sub(r"[^\w#]+", " ", key).strip()
        if not key:
            return None
    return work_type + "-" + sha256(key.encode()).hexdigest()[:12]
