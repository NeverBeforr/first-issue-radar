import type { Issue, IssueEvent, Row } from './issues'

export type Recheck = {
  state: 'pending' | 'success' | 'incomplete' | 'limited' | 'error'
  at?: string
  retryAt?: number
  batchChanged?: boolean
  item?: Issue
}

type Data = Record<string, unknown>
const object = (x: unknown): x is Data => !!x && typeof x === 'object' && !Array.isArray(x)
const stamp = (s: unknown): s is string => typeof s === 'string' && Number.isFinite(Date.parse(s))
const seconds = 1000
const origin = 'https://api.github.com/repos/'
const busy = 'GitHub 已分配负责人'
const changed = '参与状态已变化，等待下次全量核查'
const discussion = 'GitHub 上的任务已变化，请先核对最新讨论'

class Limited extends Error {
  retryAt: number
  constructor(headers: Headers) {
    super('Rate limited')
    const now = Date.now()
    const reset = Number(headers.get('x-ratelimit-reset')) * seconds
    const wait = Number(headers.get('retry-after')) * seconds
    this.retryAt = Math.min(now + 3600 * seconds, Math.max(now + 30 * seconds, reset || 0, now + (wait || 0)))
  }
}

type Read = (url: string, options: RequestInit) => Promise<Response>
async function read(url: string, signal: AbortSignal, request: Read) {
  const response = await request(url, {
    signal, cache: 'no-store', credentials: 'omit', referrerPolicy: 'no-referrer', redirect: 'error'
  })
  if (response.status === 403 || response.status === 429) throw new Limited(response.headers)
  if (!response.ok) throw new Error('GitHub unavailable')
  return { data: await response.json() as unknown, more: /rel="next"/.test(response.headers.get('link') ?? '') }
}

// The incremental check can withdraw a recommendation. Only the full collector
// can create one. Unknown edits are a reason to re-read the original discussion.
function commentSignal(c: Data): IssueEvent['type'] | undefined {
  if (object(c.user) && c.user.type === 'Bot') return
  const body = String(c.body ?? '').replace(/<!--[\s\S]*?-->|~~~[\s\S]*?~~~|\x60{3}[\s\S]*?\x60{3}|^ *>.*/gm, '')
    .replaceAll('’', "'").toLowerCase()
  if (['OWNER','MEMBER','COLLABORATOR'].includes(String(c.author_association)) &&
      /^(?:i(?:'ve| have)? )?assigned (?:this (?:issue )?to |it to |to )?(?:you|@[\w-]+)[.!]?$/.test(body.trim())) return 'confirmed'
  if (/\b(?:unassign me|stepping down|no longer working on)\b|放弃认领|退出任务/.test(body)) return 'withdraw'
  if (/(?:^|\s)\/(?:take|assign|claim)\b|\b(?:assign (?:this (?:issue )?to |it to |to )?me|claiming this|taking this)\b|认领|分配给我/.test(body)) return 'claim'
  if (/\b(?:i'm|i am|we are) (?:currently )?working on\b|正在(?:处理|开发|修改)/.test(body)) return 'progress'
  if (/\b(?:can i|could i|i will|i'll|i(?:'d| would) (?:like|love) to) (?:work on|take|implement|fix|pick up|handle|investigate)\b|我来|我想参与/.test(body)) return 'intent'
  if (/\b(?:already (?:fixed|resolved)|looks done|worth closing)\b|已经解决|已经实现/.test(body)) return 'resolution'
}

function pullSignal(pr: Data, row: Row, linked: boolean): IssueEvent | undefined {
  const url = pr.html_url
  if (typeof url !== 'string' || !Number.isSafeInteger(pr.number) || !url.endsWith('/pull/' + pr.number) || !/^https:\/\/github\.com\/[\w-]+\/[\w.-]+\/pull\/[1-9]\d*$/.test(url)
      || !stamp(pr.updated_at) || !['open','closed'].includes(String(pr.state))) throw new Error('Invalid PR')
  const sameRepo = url.startsWith(row.repo.url + '/pull/')
  if (!linked && !sameRepo) throw new Error('Unexpected repository')
  if (pr.state === 'closed') {
    if (linked && object(pr.pull_request) && pr.pull_request.merged_at) return { type:'pr_merged', url, at:pr.updated_at }
    return
  }
  const name = row.repo.full_name.toLowerCase().replace(/\./g, '\\.')
  const ref = '(?:https://github\\.com/' + name + '/issues/|' + name + '#' + (sameRepo ? '|#' : '') + ')' + row.number + '(?![\\w/])'
  const body = (String(pr.title ?? '') + '\n' + String(pr.body ?? '')).toLowerCase()
    .replace(/<!--[\s\S]*?-->|^ *>.*/gm, '')
  if (!linked && !new RegExp('(?:^|[^\\w./-])' + ref).test(body)) return
  const direct = new RegExp('^\\s*(?:[-*]\\s*)?(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?)[: \\t]+' + ref + '[ .!\\t]*$', 'm').test(body)
  return { type: direct ? (pr.draft ? 'pr_draft' : 'pr_open') : 'pr_reference', url, at:pr.updated_at }
}

function assess(row: Row, source: Data, timeline: unknown[], pulls: unknown[], truncated: boolean): Issue {
  const issue: Issue = { ...row, comments_count: Number(source.comments), updated_at: String(source.updated_at) }
  const events = new Map((row.events ?? []).map(e => [e.url, e]))
  const checks = new Map(row.checks.map(c => [c.key, c]))
  const assigned = (source.assignees as unknown[]).length > 0
  const different = Date.parse(issue.updated_at) !== Date.parse(row.updated_at) || row.comments_count !== issue.comments_count
  const previouslyAssigned = checks.get('assignee')?.state === 'found'
  checks.set('assignee', { key:'assignee', state:assigned ? 'found' : 'clear',
    detail:assigned ? busy : '未发现已分配的负责人', url:row.url })

  let comments = 0
  let claim: IssueEvent | undefined
  const related = new Map<string, IssueEvent>()
  for (const entry of timeline) {
    if (!object(entry) || typeof entry.event !== 'string') throw new Error('Invalid timeline')
    if (entry.event === 'commented') {
      const url = entry.html_url
      if (typeof url !== 'string' || !Number.isSafeInteger(entry.id) || url !== row.url + '#issuecomment-' + entry.id ||
          !object(entry.user) || typeof entry.user.type !== 'string' || typeof entry.author_association !== 'string' ||
          !/^#issuecomment-[1-9]\d*$/.test(url.slice(row.url.length)) || !stamp(entry.created_at) ||
          typeof entry.body !== 'string') throw new Error('Invalid comment')
      comments++
      const when = stamp(entry.updated_at) ? entry.updated_at : entry.created_at
      if (different && (Date.parse(when) > Date.parse(row.updated_at) || !row.comments_count)) {
        const type = commentSignal(entry)
        if (type) {
          const event = { type, at:entry.created_at, url }
          events.set(url, event)
          if (!claim || Date.parse(claim.at) <= Date.parse(event.at)) claim = event
        }
      }
    } else if (entry.event === 'cross-referenced') {
      const pr = object(entry.source) && entry.source.issue
      if (!object(pr)) { truncated = true; continue }
      if (pr.pull_request) {
        const event = pullSignal(pr, row, true)
        if (event) related.set(event.url, event)
        else if (typeof pr.html_url === 'string') events.delete(pr.html_url)
      }
    } else if (entry.event === 'connected' && stamp(entry.created_at) && Date.parse(entry.created_at) > Date.parse(row.updated_at)) {
      truncated = true
    }
  }
  for (const pr of pulls) {
    if (!object(pr) || pr.state !== 'open' || typeof pr.title !== 'string' ||
        (pr.body !== null && typeof pr.body !== 'string')) throw new Error('Invalid pull request')
    const event = pullSignal(pr, row, false)
    if (event) related.set(event.url, event)
  }
  for (const event of related.values()) events.set(event.url, event)
  const direct = [...related.values()].find(e => e.type === 'pr_open' || e.type === 'pr_draft')
  const pr = direct ?? [...related.values()].find(e => e.type === 'pr_reference') ?? [...related.values()][0]
  const oldPR = checks.get('pr')
  const priorDirect = oldPR?.url && row.status === 'taken' && oldPR.detail.includes('正在处理')
  const stillOpen = priorDirect && related.get(oldPR.url!)?.type === 'pr_reference'
  if (pr && (!stillOpen || direct)) {
    const num = pr.url.split('/').pop()
    const detail = direct ? '已有' + (pr.type === 'pr_draft' ? '草稿 ' : '') + 'PR #' + num + ' 正在处理'
      : 'PR #' + num + (pr.type === 'pr_merged' ? ' 已合并，覆盖范围待确认' : ' 提及此任务，关联程度待确认')
    checks.set('pr', { key:'pr', state:'found', url:pr.url, detail })
  } else if (!pr && oldPR?.state === 'found' && oldPR.url && (priorDirect || !events.has(oldPR.url))) {
    events.delete(oldPR.url)
    checks.set('pr', { key:'pr', state:'unknown', detail:changed, url:row.url })
  }
  if (claim) {
    const detail = claim.type === 'confirmed' ? '维护者在评论中确认了认领'
      : claim.type === 'resolution' ? '评论中有无法复现或疑似已修复的反馈，请先核实'
      : claim.type === 'withdraw' ? '评论中有认领或退出信号，请核实最新进展' : '发现新的认领留言，请先确认是否仍可参与'
    checks.set('comments', { key:'comments', state:'found', detail, url:claim.url })
  } else if (different && !truncated) {
    checks.set('comments', { key:'comments', state:'unknown', detail:discussion, url:row.url })
  }
  if (truncated || comments !== issue.comments_count) {
    issue.complete = false
    if (!claim) checks.set('comments', { key:'comments', state:'unknown', detail:'GitHub 时间线未查完', url:row.url })
  }
  issue.checks = [...checks.values()]
  issue.events = [...events.values()].sort((a,b) => Date.parse(a.at) - Date.parse(b.at)).slice(-8)
  if (assigned || direct || stillOpen || claim?.type === 'confirmed') {
    issue.status = 'taken'
    issue.reason = assigned ? busy : direct || stillOpen ? checks.get('pr')!.detail : checks.get('comments')!.detail
  } else if (row.status === 'taken' && !different && !priorDirect && !previouslyAssigned) {
    // Explicit maintainer confirmation already checked by the full collector.
    issue.reason = row.reason
  } else if (!issue.complete || different || pr || row.status === 'taken' || row.status === 'excluded') {
    issue.status = 'confirm'
    issue.reason = claim ? checks.get('comments')!.detail : pr ? checks.get('pr')!.detail
      : !issue.complete ? 'GitHub 时间线未查完' : different ? discussion : changed
  }
  return issue
}

export async function recheckIssue(row: Row, signal: AbortSignal, request: Read = fetch): Promise<Recheck> {
  const repo = row.repo.full_name
  const base = origin + repo
  if (!/^[\w-]+\/[\w.-]+$/.test(repo) || /\/\.{1,2}$/.test(repo) ||
      row.repo.url !== 'https://github.com/' + repo || !Number.isSafeInteger(row.number) || row.number < 1 ||
      row.url !== row.repo.url + '/issues/' + row.number) return { state:'error' }
  const path = base + '/issues/' + row.number
  try {
    const { data } = await read(path, signal, request)
    if (!object(data) || data.node_id !== row.id || data.number !== row.number || data.html_url !== row.url || data.url !== path ||
        data.pull_request || typeof data.locked !== 'boolean' || !['open','closed'].includes(String(data.state)) ||
        !stamp(data.updated_at) || Date.parse(data.updated_at) < Date.parse(row.updated_at) ||
        !Array.isArray(data.assignees) || !Number.isSafeInteger(data.comments) || Number(data.comments) < 0) {
      throw new Error('Invalid issue')
    }
    let item: Issue
    if (data.state === 'closed' || data.locked) {
      item = { ...row, status:'excluded', reason:data.locked ? '讨论已锁定' : 'Issue 已关闭',
        updated_at:data.updated_at, comments_count:Number(data.comments) }
    } else {
      const [timeline, prs] = await Promise.allSettled([
        read(path + '/timeline?per_page=100', signal, request),
        read(base + '/pulls?state=open&sort=updated&direction=desc&per_page=100', signal, request)
      ])
      const history = timeline.status === 'fulfilled' && Array.isArray(timeline.value.data) ? timeline.value.data : null
      const open = prs.status === 'fulfilled' && Array.isArray(prs.value.data) ? prs.value.data : null
      const incomplete = !history || !open
      const limited = [timeline, prs].find(r => r.status === 'rejected' && r.reason instanceof Limited)
      try {
        item = assess(row, data, history ?? [], open ?? [], incomplete || (timeline.status === 'fulfilled' && timeline.value.more))
      } catch (error) {
        if (!data.assignees.length) throw error
        // A malformed secondary response does not undo a verified assignment.
        item = assess(row, data, [], [], true)
      }
      if (incomplete) {
        const evidence = data.assignees.length || data.updated_at !== row.updated_at ||
          data.comments !== row.comments_count || item.checks.some(c => c.state === 'found')
        const partial = evidence ? item : undefined
        if (limited?.status === 'rejected') return { state:'limited', retryAt:limited.reason.retryAt, item:partial }
        if (!partial) return { state:'error' }
      }
      if (!item.complete) return { state:'incomplete', item }
    }
    return { state:'success', at:new Date().toISOString(), retryAt:Date.now()+30*seconds, item }
  } catch (e) {
    return e instanceof Limited ? { state:'limited', retryAt:e.retryAt } : { state:'error' }
  }
}

// Always compare against the original snapshot. A partially failed request
// may have advanced the comment count without obtaining the new comments.
export async function recheckViewer(row: Row, baseline: Issue, signal: AbortSignal): Promise<Recheck> {
  const result = await recheckIssue({ ...row, ...baseline }, signal)
  if (result.item && Date.parse(result.item.updated_at) < Date.parse(row.updated_at)) return { state:'error' }
  if (result.item?.status === 'recommended' && row.status !== 'recommended') {
    result.item.status = 'confirm'
    result.item.reason = changed
  }
  return result
}

export function carryChecks(items: Issue[], old: Record<string, Recheck>) {
  const kept: Record<string, Recheck> = {}
  for (const item of items) {
    const live = old[item.id]
    const result = live?.item
    if (!live || !result || result.url !== item.url || result.status === 'recommended' ||
        item.status !== 'recommended' || !item.complete || item.stale_source || !item.checked_at ||
        Date.parse(result.updated_at) < Date.parse(item.updated_at)) continue
    // The issue or a linked PR may be newer even if a secondary request failed.
    // A later failed retry must not erase previously verified evidence.
    const evidenceAt = Math.max(live.at ? Date.parse(live.at) : 0, Date.parse(result.updated_at),
      ...(result.events ?? []).map(e => Date.parse(e.at)))
    if (!(evidenceAt > Date.parse(item.checked_at))) continue
    const { status, reason, checks, events, comments_count, updated_at, complete } = result
    kept[item.id] = { ...live, item:{ ...item, status, reason, checks, events, comments_count, updated_at, complete } }
  }
  return kept
}
