import type { Recheck } from './recheck'
export const labels = {
  recommended: '推荐参与', confirm: '建议确认', taken: '有人参与', excluded: '暂不推荐'
} as const
export type Status = keyof typeof labels
export const workLabels = {
  code: '代码开发', test: '测试验证', tooling: '工程配置', docs: '文档编写', content: '翻译与内容', unknown: '工作未明'
} as const
export type Work = keyof typeof workLabels
export function workLabel(work?: string) {
  return work && Object.hasOwn(workLabels, work) ? workLabels[work as Work] : workLabels.unknown
}
export function isPractice(work?: string) {
  return work === 'code' || work === 'test' || work === 'tooling'
}
export const eventLabels = {
  inquiry: '询问任务状态', intent: '表达参与意向', claim: '申请认领', confirmed: '维护者确认认领',
  progress: '报告开发进展', withdraw: '参与者退出', release: '维护者重新开放', resolution: '疑似已解决',
  partial: '部分实现', pr_open: '关联 PR 进行中', pr_draft: '关联 PR 仍为草稿', pr_reference: 'PR 提及此任务',
  pr_possible: '可能相关的 PR', pr_merged: 'PR 已合并', pr_closed: 'PR 已关闭，未合并', silent: '此后超 90 天未识别到新进展'
} as const
export type IssueEvent = { type: keyof typeof eventLabels; at: string; url: string }
export type Check = {
  key: 'assignee' | 'comments' | 'pr'
  state: 'clear' | 'found' | 'unknown'
  detail: string
  url?: string | null
}
export type Issue = {
  id: string; repo_id: string; number: number; title: string; excerpt: string; url: string
  labels: string[]; kind: string; difficulty: string; difficulty_reason: string
  status: Status; reason: string; checks: Check[]
  created_at: string; updated_at: string; checked_at: string | null; comments_count: number; complete: boolean
  stale_source?: boolean; has_repro?: boolean
  work_type?: Work; template_key?: string | null; events?: IssueEvent[]
}
export type Repository = {
  id: string; full_name: string; language: string; description: string; stars: number
  url: string; contributing_url: string | null; pushed_at: string; area: string
  last_maintained_at?: string | null; maintenance_url?: string | null; refresh_status?: 'ok' | 'stale'
}
export type Metadata = {
  batch_id: string; generated_at: string; last_success_at: string; ttl_hours: number
  candidate_count: number; issue_count: number; checked_count: number; truncated_labels: string[]
  partial?: boolean; failed_repos?: number; skipped_repos?: number; stale_repos?: number
  repository_count?: number; configured_repos?: number; successful_repos?: number
}
type Batch<T> = { batch_id: string; items: T[] }

export function githubUrl(url: string) {
  try {
    const u = new URL(url)
    return u.origin === 'https://github.com' && !u.username && !u.password
  } catch { return false }
}

export const issueName = (repo: Repository, issue: Issue) => repo.full_name + '#' + issue.number
export const validRepo = (name: string) => /^[a-z0-9-]+\/[\w.-]+$/i.test(name) && !/\/\.{1,2}$/.test(name)

function validEvent(event: IssueEvent, issue: Issue) {
  if (!event || typeof event.type !== 'string' || !Object.hasOwn(eventLabels, event.type)
      || typeof event.at !== 'string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)$/.test(event.at)
      || !Number.isFinite(Date.parse(event.at)) || typeof event.url !== 'string' || !githubUrl(event.url)) return false
  const pr = /^https:\/\/github\.com\/([^/]+\/[^/]+)\/pull\/[1-9]\d*$/.exec(event.url)
  if (pr) return validRepo(pr[1]!)
  return event.url.startsWith(issue.url) && /^#issuecomment-[1-9]\d*$/.test(event.url.slice(issue.url.length))
}

// Static files can land in different browser or proxy caches during deployment.
export function validateSnapshot(meta: Metadata, repos: Batch<Repository>, issues: Batch<Issue>) {
  const repoMap = new Map(repos.items.map(r => [r.id, r]))
  if (!meta.batch_id || [repos, issues].some(x => x.batch_id !== meta.batch_id)
      || !repoMap.size || repoMap.size !== repos.items.length
      || (meta.repository_count !== undefined && meta.repository_count !== repoMap.size)
      || repos.items.some(repo => !repo.id || !validRepo(repo.full_name) || repo.url !== 'https://github.com/' + repo.full_name
        || (repo.contributing_url && !githubUrl(repo.contributing_url))
        || (repo.maintenance_url && !githubUrl(repo.maintenance_url)))
      || !Number.isFinite(Date.parse(meta.generated_at)) || !(meta.ttl_hours > 0)
      || !Array.isArray(issues.items) || meta.issue_count !== issues.items.length
      || new Set(issues.items.map(i => i.id)).size !== issues.items.length
      || new Set(issues.items.map(i => i.url)).size !== issues.items.length
      || issues.items.some(i => !i.id || !repoMap.has(i.repo_id) || !Object.hasOwn(labels, i.status)
        || !Number.isSafeInteger(i.number) || i.number <= 0 || i.url !== repoMap.get(i.repo_id)?.url + '/issues/' + i.number
        || !Array.isArray(i.labels) || !Array.isArray(i.checks)
        || (i.work_type !== undefined && (typeof i.work_type !== 'string' || !Object.hasOwn(workLabels, i.work_type)))
        || (i.template_key != null && typeof i.template_key !== 'string')
        || (i.events !== undefined && (!Array.isArray(i.events) || i.events.length > 8 ||
          i.events.some((event, index, all) => !validEvent(event, i)
            || (index > 0 && Date.parse(event.at) < Date.parse(all[index-1]!.at)))))
        || i.checks.some(check => !['assignee','comments','pr'].includes(check.key)
          || (check.url && !githubUrl(check.url))))) {
    throw new Error('Invalid or mixed snapshot')
  }
  return { repoMap, repos: repos.items, issues: issues.items, meta }
}

export function isViewer() {
  return typeof location === 'undefined' || ['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname)
}
export async function loadSnapshot() {
  // A bundled snapshot may contain a repository removed from a newer public batch.
  // Only local development uses the three files. At the edge fail closed and retry.
  if (!isViewer()) {
    const response = await fetch('/api/v2/snapshot', { cache: 'no-store', signal: AbortSignal.timeout(10000) })
    if (!response.ok) throw new Error('Snapshot unavailable')
    const { metadata, repositories, issues } = await response.json()
    return validateSnapshot(metadata, repositories, issues)
  }
  const read = async (name: string) => {
    const res = await fetch('/data/' + name + '.json', { cache: 'no-store' })
    if (!res.ok) throw new Error('Snapshot unavailable')
    return res.json()
  }
  const [meta, repos, issues] = await Promise.all(['metadata', 'repositories', 'issues'].map(read))
  return validateSnapshot(meta, repos, issues)
}

// Batch freshness and the expiration of an individual recommendation are separate.
export function snapshotDelayed(generatedAt: string, now: number) {
  return now - Date.parse(generatedAt) > 90 * 60_000
}

export function visibleIssue(item: Issue, now: number, ttlHours: number, repo?: Repository) {
  const time = Date.parse(item.checked_at || '')
  const expired = !Number.isFinite(time) || time > now + 60000 || now - time > ttlHours * 3600000
  const sourceFailed = item.stale_source || repo?.refresh_status === 'stale'
  const stale = expired || !!sourceFailed
  const incomplete = !item.complete || ['assignee', 'comments', 'pr'].some(key =>
    !item.checks.some(c => c.key === key && ['found', 'clear'].includes(c.state)))
  const conflicting = item.status === 'recommended' && item.checks.some(c => c.state !== 'clear')
  const downgrade = (stale || incomplete || conflicting) && item.status === 'recommended'
  const status: Status = downgrade ? 'confirm' : item.status
  const warning = sourceFailed ? '仓库更新失败，保留上次核查结果。请到 GitHub 确认。'
    : expired ? '核查时间已过期或缺失，请到 GitHub 确认最新状态。'
    : incomplete ? '部分信息未查完，请回到原文确认。'
    : conflicting ? '参与核查结果有冲突，请回到原文确认。' : ''
  return { ...item, status, stale, warning, reason: downgrade ? warning : item.reason }
}
export type VisibleIssue = ReturnType<typeof visibleIssue>
export type Row = VisibleIssue & { repo: Repository; snapshotComplete: boolean }

export const defaults = {
  q: '', language: '', area: '', kind: '', work: '', practice: '', difficulty: '', age: '', repo: '',
  state: 'all', order: 'recommended', view: 'issues', issue: ''
}
export type Route = typeof defaults
export const dimensions = ['language','area','work','kind','difficulty','age'] as const
export const states = ['all','recommended','confirm','taken'] as const
// An explicit work filter takes precedence unless the user just switched practice on.
export function applyFilters(route: Route, patch: Partial<Route>): Route {
  const next = { ...route, ...patch }
  if (!Object.hasOwn(workLabels, next.work)) next.work = ''
  if (next.practice !== '1') next.practice = ''
  if (next.practice && next.work && !isPractice(next.work)) {
    if (patch.practice === '1' && !patch.work) next.work = ''
    else next.practice = ''
  }
  return next
}
export function parseRoute(search: string): Route {
  const p = new URLSearchParams(search)
  const r = { ...defaults }
  for (const key of Object.keys(r) as (keyof Route)[]) {
    r[key] = p.get(key)?.slice(0, 500) || defaults[key]
  }
  if (!['issues','repos','saved'].includes(r.view)) r.view = 'issues'
  if (!['created','updated','recommended'].includes(r.order)) r.order = 'recommended'
  if (!states.some(s => s === r.state)) r.state = 'all'
  if (!['1','3','7','30'].includes(r.age)) r.age = ''
  if (!validRepo(r.repo)) r.repo = ''
  return applyFilters(defaults, r)
}
export function shareable(r: Route) {
  const p = new URLSearchParams()
  for (const key of Object.keys(r) as (keyof Route)[]) if (r[key] !== defaults[key]) p.set(key, r[key])
  return p.toString() ? '?' + p : ''
}

export function filterIssues(rows: Row[], r: Route, now: number) {
  const term = r.q.trim().toLowerCase()
  return rows.filter(i => i.status !== 'excluded'
    && (!r.repo || r.repo === i.repo.full_name)
    && (!r.language || r.language === i.repo.language)
    && (!r.area || r.area === i.repo.area)
    && (!r.work || r.work === (i.work_type ?? 'unknown'))
    && (!r.practice || isPractice(i.work_type))
    && (!r.kind || r.kind === i.kind)
    && (!r.difficulty || r.difficulty === i.difficulty)
    && (!r.age || now - Date.parse(i.created_at) <= Number(r.age) * 86400000)
    && (!term || [i.repo.full_name, i.title, '#' + i.number, i.kind, ...i.labels].join(' ').toLowerCase().includes(term)))
}

// Show a location only when the public excerpt itself names a source file.
export function mentionedFile(i: Pick<Issue, 'excerpt'>) {
  return i.excerpt.match(/(?:^|[\s(:])((?:[\w.-]+\/)*[\w.-]+\.(?:py|tsx?|jsx?|go|rs|java|cpp|php|vue|kt|sh|ya?ml))(?=[\s,:;)]|\.(?:\s|$)|$)/i)?.[1]
}

function evidenceScore(i: Row) {
  return Number(i.difficulty === '首次贡献') * 4 + Number(!!i.has_repro) * 2 + Number(i.excerpt.length >= 60)
    + Number(!!mentionedFile(i)) * 2 + Number(!!i.repo.contributing_url)
}

// Never promote an uncertain task above a recommendation. Interleave repositories
// independently in each tier so a second coding task can outrank unrelated content.
export function sortIssues(rows: Row[], order: string) {
  const field = order === 'created' ? 'created_at' : 'updated_at'
  const recent = (a: Row, b: Row) => Date.parse(b[field]) - Date.parse(a[field]) || b.number - a.number
    || a.repo.full_name.localeCompare(b.repo.full_name)
  if (order !== 'recommended') return [...rows].sort(recent)
  const output: Row[] = []
  for (const status of states.slice(1)) {
    for (const practice of [true, false]) {
      const counts = new Map<string, number>()
      const ordered = rows.filter(i => i.status === status && isPractice(i.work_type) === practice)
        .sort((a, b) => evidenceScore(b) - evidenceScore(a) || recent(a, b))
        .map(item => {
          const rank = counts.get(item.repo_id) ?? 0
          counts.set(item.repo_id, rank + 1)
          return { rank, item }
        })
      output.push(...ordered.sort((a, b) => a.rank - b.rank).map(x => x.item))
    }
  }
  return output
}

// Group only after filtering. Keeping the original indices preserves chronological
// sorting when expanded, including for non-contiguous groups.
export function issueGroups(rows: Row[]) {
  const groups = new Map<string, Row[]>()
  for (const row of rows) {
    if (!row.template_key) continue
    const key = JSON.stringify([row.repo_id, row.status, row.work_type ?? 'unknown', row.template_key])
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key)!.push(row)
  }
  const membership = new Map<string, string>()
  for (const [key, members] of groups) {
    if (members.length < 2) groups.delete(key)
    else for (const row of members) membership.set(row.id, key)
  }
  return { groups, membership }
}

export type Saved = { id: string; title: string; url: string; type: 'issue' | 'repo' }
export function readSaved(input: string | null): Saved[] {
  try {
    const data = JSON.parse(input || '[]')
    return Array.isArray(data) ? data.filter(s => s && typeof s.id === 'string' && typeof s.title === 'string'
      && ['repo','issue'].includes(s.type) && githubUrl(s.url)
      && /^https:\/\/github\.com\/[\w-]+\/[\w.-]+(\/issues\/\d+)?$/.test(s.url)) : []
  } catch { return [] }
}

// A recheck is tied to one issue and one batch. Never merge arbitrary fields
// into a displayed issue or present an older result as a fresh decision.
export async function recheckPublished(row: Row, batch: string, signal: AbortSignal): Promise<Recheck> {
  try {
    const response = await fetch('/api/v2/recheck?id=' + encodeURIComponent(row.id),
      { signal, cache:'no-store', credentials:'omit', redirect:'error' })
    if (response.status === 404) return {state:'error', batchChanged:true}
    if (!response.ok && response.status !== 429) throw new Error('Unavailable')
    const body = await response.json().catch(() => ({}))
    const limited = response.status === 429
    const retryAt = Math.min(Date.now()+3600000,Math.max(Number(body?.retryAt) || 0,Date.now()+30000))
    if (limited && !body?.item) return { state:'limited', retryAt }
    const update: Issue = body.item
    if (body.batch !== batch) return { state:'error', batchChanged:true }
    if (update?.id !== row.id || !(limited ? body.state === 'limited' : ['success','incomplete'].includes(body.state))
        || typeof update.reason !== 'string' || !Object.hasOwn(labels,update.status)
        || !Number.isFinite(Date.parse(update.updated_at)) || Date.parse(update.updated_at) < Date.parse(row.updated_at)
        || !Number.isSafeInteger(update.comments_count) || update.comments_count < 0
        || !Array.isArray(update.events) || update.events.length > 8 || update.events.some(e => !validEvent(e,row))
        || !Array.isArray(update.checks) || update.checks.length !== 3 || update.checks.some(c =>
          !['assignee','comments','pr'].includes(c.key) || !['clear','found','unknown'].includes(c.state)
            || typeof c.detail !== 'string' || (c.url && !githubUrl(c.url)))
        || typeof update.complete !== 'boolean') throw new Error('Invalid result')
    const {status,reason,updated_at,comments_count,checks,events,complete} = update
    const item = { ...row, status, reason, updated_at, comments_count, checks, events, complete }
    if (limited) return { state:'limited', retryAt, item:{...item, complete:false} }
    if (body.state === 'incomplete') return {state:'incomplete', item:{...item, complete:false}}
    if (!Number.isFinite(Date.parse(body.at)) || Date.parse(body.at) > Date.now() + 5*60000) throw new Error('Invalid time')
    // The edge compares against its snapshot. It cannot see an earlier
    // on-demand result in this tab, and must never re-promote that issue.
    if (status === 'recommended' && row.status !== 'recommended') {
      item.status = 'confirm'
      item.reason = '参与状态已变化，等待下次全量核查'
    }
    return {state:'success', at:body.at, retryAt:Date.now()+30000, item}
  } catch { return { state:'error' } }
}
