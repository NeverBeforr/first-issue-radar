"""只向 github.com 发送查询。登录凭据由 gh 处理，不记录响应或 stderr。"""

import json
import subprocess
import time

# 每个标签单独分页，避免把并集误当成交集。详情只查入围节点。
REPOSITORY = """
query($owner:String!, $name:String!) {
  repository(owner:$owner,name:$name) {
    id nameWithOwner visibility isArchived isDisabled pushedAt stargazerCount
    description primaryLanguage { name } defaultBranchRef { name }
    root:object(expression:"HEAD:CONTRIBUTING.md"){ __typename }
    docs:object(expression:"HEAD:docs/CONTRIBUTING.md"){ __typename }
    github:object(expression:"HEAD:.github/CONTRIBUTING.md"){ __typename }
    %s
  }
}
"""
LIST = """
  issues(first:30, after:%s, labels:[%s], states:[OPEN],
         orderBy:{field:CREATED_AT,direction:DESC}){
    nodes {
      id number title createdAt updatedAt locked
      comments { totalCount }
      assignees { totalCount }
      closedByPullRequestsReferences(first:8,includeClosedPrs:false) { nodes { state } }
    }
    pageInfo { hasNextPage endCursor }
  }
"""
DETAIL = """
query($ids:[ID!]!) {
 nodes(ids:$ids) {
   ... on Issue {
     id number title body state locked createdAt updatedAt
     repository { id visibility isArchived isDisabled }
     labels(first:50) { totalCount nodes { name } }
     assignees { totalCount }
     comments(last:60) {
       totalCount nodes { url createdAt authorAssociation body author {__typename login} }
     }
     closedByPullRequestsReferences(first:20,includeClosedPrs:true) {
       totalCount nodes { ...pr }
     }
     timelineItems(last:60,itemTypes:[CROSS_REFERENCED_EVENT]) {
       totalCount nodes {
         ... on CrossReferencedEvent {willCloseTarget source { __typename ...pr }}
       }
     }
   }
 }
}
fragment pr on PullRequest {
 number url state mergedAt updatedAt isDraft title body repository {visibility}
}
"""
RECENT_PRS = """
query($owner:String!, $name:String!, $limit:Int!) {
  repository(owner:$owner, name:$name) {
    id visibility isArchived isDisabled
    pullRequests(first:$limit,states:[OPEN],orderBy:{field:UPDATED_AT,direction:DESC}) {
      nodes { number url state title body isDraft updatedAt author { login } }
    }
  }
}
"""


class FetchError(RuntimeError):
    """无凭据和原始响应的公共错误。"""


class Unavailable(FetchError):
    """已知仓库不符合收录条件，不能沿用旧数据。"""


def query(document, **variables):
    payload = json.dumps({"query": document, "variables": variables})
    for attempt in range(3):
        try:
            proc = subprocess.run(
                ["gh", "api", "graphql", "--hostname", "github.com", "--input", "-"],
                input=payload.encode(), capture_output=True, timeout=40,
            )
            response = json.loads(proc.stdout)
            if any(e.get("type") == "NOT_FOUND" and e.get("path") == ["repository"]
                   for e in response.get("errors", [])):
                raise Unavailable("目标仓库不可见。")
            if any(e.get("type") == "RATE_LIMITED" for e in response.get("errors", [])):
                raise FetchError("GitHub 查询配额不足。")
            if proc.returncode or response.get("errors") or not response.get("data"):
                raise ValueError
            return response["data"]
        except (OSError, subprocess.SubprocessError, ValueError):
            if attempt < 2:
                time.sleep(1 + 2 * attempt)
    raise FetchError("GitHub 查询失败，请检查 gh 登录、网络、接口权限及配额。")


def discover(config):
    """结果按标签独立分页，返回确实被截断的标签。"""
    owner, name = config["repository"].split("/")
    outstanding = dict.fromkeys(config["labels"])
    seen = {}
    repo = None
    for _ in range(config["pages_per_label"]):
        fields = "\n".join(
            f"l{i}:" + LIST % (json.dumps(cursor), json.dumps(label))
            for i, (label, cursor) in enumerate(outstanding.items())
        )
        page = query(REPOSITORY % fields, owner=owner, name=name)["repository"]
        if not page or page["visibility"] != "PUBLIC" or page["isArchived"] or page["isDisabled"]:
            raise Unavailable("仓库不可公开采集、已禁用或已归档。")
        if repo and page["id"] != repo["id"]:
            raise FetchError("分页期间仓库发生变化。")
        repo = page
        remaining = {}
        for i, label in enumerate(outstanding):
            conn = page.pop(f"l{i}")
            for item in conn["nodes"]:
                # GraphQL repository.issues 只返回 Issue，不包含 PR。
                if not item["locked"] and "pull_request" not in item and item.get("__typename", "Issue") == "Issue":
                    candidate = seen.setdefault(item["id"], {**item, "matches": []})
                    if label not in candidate["matches"]:
                        candidate["matches"].append(label)
            if conn["pageInfo"]["hasNextPage"]:
                remaining[label] = conn["pageInfo"]["endCursor"]
        outstanding = remaining
        if not remaining:
            break
    # 先核查明确面向新人的标签，再用仅有 help wanted 的任务补足上限。
    rows = sorted(seen.values(), key=lambda row: (
        any(label != "help wanted" for label in row["matches"]), row["createdAt"], row["number"]
    ), reverse=True)
    return repo, rows, list(outstanding)


def details(ids):
    for start in range(0, len(ids), 5):
        batch = ids[start:start + 5]
        nodes = query(DETAIL, ids=batch)["nodes"]
        if [n and n.get("id") for n in nodes] != batch:
            raise FetchError("任务详情不完整，停止切换快照。")
        yield from nodes


def recent_prs(repo, limit):
    """每个仓库在一轮内复用一份近期 PR 列表。仅供内存匹配。"""
    owner, name = repo["full_name"].split("/")
    source = query(RECENT_PRS, owner=owner, name=name, limit=limit)["repository"]
    if (not source or source["id"] != repo["id"] or source["visibility"] != "PUBLIC"
            or source["isArchived"] or source["isDisabled"]):
        raise Unavailable("仓库状态变更。")
    prs = source["pullRequests"]["nodes"]
    if any(not pr or pr["state"] != "OPEN" for pr in prs):
        raise FetchError("近期 PR 数据不完整。")
    return prs
