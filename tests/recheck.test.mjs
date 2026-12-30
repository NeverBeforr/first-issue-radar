import { test } from 'node:test'
import assert from 'node:assert/strict'
import { visibleIssue } from '../utils/issues.ts'
import { carryChecks, recheckIssue, recheckViewer } from '../utils/recheck.ts'

const repo = { id: 'r', full_name: 'demo/tool', url: 'https://github.com/demo/tool', refresh_status: 'ok' }
const api = 'https://api.github.com/repos/' + repo.full_name
const issueUrl = api + '/issues/42'
const timelineUrl = issueUrl + '/timeline?per_page=100'
const pullsUrl = api + '/pulls?direction=desc&per_page=100&sort=updated&state=open'
const ago = minutes => new Date(Date.now() - minutes * 60000).toISOString()
const fresh = ago(1)
const sample = {
  id: 'issue-node', number: 42, repo, repo_id: repo.id, url: repo.url + '/issues/42',
  title: 'Fix sample parser', labels: ['good first issue'], created_at: ago(90),
  updated_at: ago(60), checked_at: ago(30), comments_count: 0, complete: true,
  status: 'recommended', reason: '有新人标签', stale: false, warning: '',
  checks: ['assignee', 'comments', 'pr'].map(key => ({ key, state: 'clear', detail: '无' }))
}
const issue = {
  node_id: sample.id, number: 42, url: issueUrl, html_url: sample.url, repository_url: api,
  title: sample.title, labels: sample.labels.map(name => ({ name })), created_at: sample.created_at,
  updated_at: sample.updated_at, comments: 0, state: 'open', locked: false, assignees: []
}
const comment = {
  event: 'commented', id: 111, html_url: sample.url + '#issuecomment-111',
  user: { type: 'User', login: 'actor-a' }, author_association: 'NONE',
  body: 'Could you please assign it to me?', created_at: fresh, updated_at: fresh
}
const newComment = { comments: 1, updated_at: fresh }
const pr = {
  number: 7, url: api + '/pulls/7', html_url: repo.url + '/pull/7', updated_at: fresh,
  title: 'Improve the parser', body: 'Fixes #42', state: 'open', draft: false
}
const check = (item, key) => item.checks.find(c => c.key === key)

function canonical(url) {
  const target = new URL(url)
  target.searchParams.sort()
  return target.href
}

// Every case uses the public entry point. Unrecognised requests cannot reach the network.
function github(t) {
  const replies = new Map()
  const mock = t.mock.method(globalThis, 'fetch', async url => {
    const data = replies.get(canonical(url))
    if (data instanceof Error) throw data
    return data instanceof Response ? data : Response.json(data)
  })
  return async ({ row = sample, patch = {}, source = { ...issue, ...patch }, timeline = [], pulls = [] } = {}) => {
    replies.set(issueUrl, source)
    replies.set(timelineUrl, timeline)
    replies.set(pullsUrl, pulls)
    mock.mock.resetCalls()
    const signal = new AbortController().signal
    const result = await recheckIssue(row, signal)
    for (const { arguments: [url, init] } of mock.mock.calls) {
      assert.ok(replies.has(canonical(url)))
      assert.equal(init.signal, signal)
      assert.equal(init.method ?? 'GET', 'GET')
      assert.equal(init.credentials, 'omit')
      assert.equal(init.referrerPolicy, 'no-referrer')
      assert.equal(init.redirect, 'error')
      assert.equal(init.cache, 'no-store')
      const headers = new Headers(init.headers)
      assert.ok(!headers.has('authorization') && !headers.has('cookie'))
    }
    return result
  }
}

test('未变化时匿名读取三个端点，只记录手动核查时间且不修改旧快照', async t => {
  const run = github(t)
  const row = structuredClone(sample)
  const start = Date.now()
  const result = await run({ row })
  const urls = globalThis.fetch.mock.calls.map(call => canonical(call.arguments[0]))
  assert.equal(urls[0], issueUrl)
  assert.deepEqual(urls.sort(), [issueUrl, timelineUrl, pullsUrl].sort())
  assert.equal(result.state, 'success')
  assert.ok(Date.parse(result.at) >= start && Date.parse(result.at) <= Date.now())
  assert.equal(result.item.checked_at, row.checked_at)
  assert.equal(result.item.status, 'recommended')
  assert.deepEqual(row, sample)
})

test('仓库路径、来源或编号无效时不发请求', async t => {
  const run = github(t)
  for (const name of ['demo/..', 'demo/tool?x=1', 'demo/tool/extra']) {
    const url = 'https://github.com/' + name
    const row = { ...sample, repo: { ...repo, full_name: name, url }, url: url + '/issues/42' }
    assert.equal((await run({ row })).state, 'error')
    assert.equal(globalThis.fetch.mock.callCount(), 0)
  }
  for (const patch of [{ url: 'https://example.invalid/issues/42' }, { number: 0 }, { number: 1.5 }]) {
    assert.equal((await run({ row: { ...sample, ...patch } })).state, 'error')
    assert.equal(globalThis.fetch.mock.callCount(), 0)
  }
})

test('拒绝其他 Issue、PR、倒退的时间和不完整字段，不再索取时间线', async t => {
  const run = github(t)
  for (const patch of [
    { number: 43 }, { node_id: 'different' }, { html_url: sample.url + '0' },
    { url: api + '/issues/43' }, { pull_request: {} }, { updated_at: ago(70) },
    { locked: null }, { assignees: null }, { comments: -1 }
  ]) {
    const result = await run({ patch })
    assert.equal(result.state, 'error', JSON.stringify(patch))
    assert.equal(result.at, undefined)
    assert.equal(globalThis.fetch.mock.callCount(), 1)
  }
})

test('有负责人或维护者确认认领时标记有人参与', async t => {
  const run = github(t)
  const assigned = await run({ patch: { assignees: [{ login: 'actor-a', type: 'User' }], updated_at: fresh } })
  assert.equal(assigned.item.status, 'taken')
  assert.equal(check(assigned.item, 'assignee').state, 'found')
  const owner = { ...comment, author_association: 'MEMBER', body: 'Assigned to @actor-b.' }
  const confirmed = await run({ patch: newComment, timeline: [owner] })
  assert.equal(confirmed.item.status, 'taken')
  assert.equal(confirmed.item.events[0].type, 'confirmed')
})

test('申请认领降为建议确认，保留证据链接但不存用户名或评论原文', async t => {
  const run = github(t)
  const result = await run({ patch: newComment, timeline: [comment] })
  assert.equal(result.state, 'success')
  assert.equal(result.item.status, 'confirm')
  assert.equal(result.item.comments_count, 1)
  assert.equal(check(result.item, 'comments').url, comment.html_url)
  assert.deepEqual(result.item.events, [{ type: 'claim', at: fresh, url: comment.html_url }])
  for (const text of [comment.user.login, comment.body]) assert.ok(!JSON.stringify(result).includes(text))
  for (const patch of [{ body: '> /claim' }, { user: { type: 'Bot', login: 'demo[bot]' } }]) {
    const edited = await run({ patch: newComment, timeline: [{ ...comment, ...patch }] })
    assert.equal(edited.item.status, 'confirm')
    assert.deepEqual(edited.item.events, [])
  }
})

test('开放 PR 区分直接解决、草稿、仅提及、同号跨仓和不同编号', async t => {
  const run = github(t)
  for (const [patch, status, event] of [
    [{}, 'taken', 'pr_open'],
    [{ body: 'Closes demo/tool#42', draft: true }, 'taken', 'pr_draft'],
    [{ body: 'Related to #42' }, 'confirm', 'pr_reference'],
    [{ body: 'This does not fix #42' }, 'confirm', 'pr_reference'],
    [{ body: 'Fixes #420' }, 'recommended'],
    [{ body: 'Fixes other/tool#42' }, 'recommended'],
    [{ body: '> Fixes #42' }, 'recommended']
  ]) {
    const { item } = await run({ pulls: [{ ...pr, ...patch }] })
    assert.equal(item.status, status, patch.body)
    assert.deepEqual(item.events, event ? [{ type: event, url: pr.html_url, at: fresh }] : [])
    if (event) assert.equal(check(item, 'pr').url, pr.html_url)
  }
})

test('仅出现在时间线中的关联 PR 也要核查，并与最近 PR 去重', async t => {
  const run = github(t)
  const linked = { ...pr, pull_request: { url: pr.url, merged_at: null } }
  const timeline = [{ event: 'cross-referenced', created_at: fresh, source: { type: 'issue', issue: linked } }]
  for (const pulls of [[], [pr]]) {
    const { item } = await run({ timeline, pulls })
    assert.equal(item.status, 'taken')
    assert.deepEqual(item.events, [{ type: 'pr_open', url: pr.html_url, at: fresh }])
  }
})

test('已接手的 PR 关闭后移除进行中的证据，等待全量核查再推荐', async t => {
  const run = github(t)
  const active = await run({ pulls: [pr] })
  assert.equal(active.item.status, 'taken')
  const closed = { ...pr, state: 'closed', pull_request: { url: pr.url, merged_at: null } }
  const timeline = [{ event: 'cross-referenced', created_at: fresh, source: { type: 'issue', issue: closed } }]
  const result = await run({ row: { ...active.item, repo }, timeline })
  assert.equal(result.item.status, 'confirm')
  assert.ok(!result.item.events.some(e => e.type === 'pr_open'))
  assert.notEqual(check(result.item, 'pr').state, 'found')
})

test('关闭或锁定后排除，不请求评论或 PR', async t => {
  const run = github(t)
  for (const patch of [{ state: 'closed' }, { locked: true }]) {
    const result = await run({ patch: { ...patch, updated_at: fresh } })
    assert.equal(result.state, 'success')
    assert.equal(result.item.status, 'excluded')
    assert.equal(globalThis.fetch.mock.callCount(), 1)
  }
})

test('时间线分页未读完或评论数不符时不能确认成功', async t => {
  const run = github(t)
  const link = '<' + timelineUrl + '&page=2>; rel="next"'
  for (const options of [
    { timeline: Response.json([], { headers: { link } }) },
    { patch: newComment, timeline: [] }
  ]) {
    const result = await run(options)
    assert.equal(result.state, 'incomplete')
    assert.equal(result.at, undefined)
    assert.equal(result.item.complete, false)
    assert.equal(result.item.status, 'confirm')
    assert.equal(check(result.item, 'comments').state, 'unknown')
  }
})

test('不接受错配的评论或开放 PR 证据', async t => {
  const run = github(t)
  for (const options of [
    { patch: newComment, timeline: [{ ...comment, html_url: sample.url + '0#issuecomment-111' }] },
    { patch: newComment, timeline: [{ ...comment, id: 112 }] },
    { pulls: [{ ...pr, html_url: 'https://github.com/other/tool/pull/7' }] },
    { pulls: [{ ...pr, number: 8 }] },
    { pulls: [{ ...pr, updated_at: 'bad' }] }
  ]) {
    const result = await run(options)
    assert.ok(['error', 'incomplete'].includes(result.state), JSON.stringify(options))
    assert.equal(result.at, undefined)
  }
})

test('评论缺少身份、角色或时间，开放 PR 缺少状态或正文时不记成功', async t => {
  const run = github(t)
  for (const field of ['user', 'author_association', 'created_at', 'body']) {
    const result = await run({ patch: newComment, timeline: [{ ...comment, [field]: undefined }] })
    assert.notEqual(result.state, 'success', field)
    assert.equal(result.at, undefined)
  }
  for (const field of ['number', 'html_url', 'state', 'updated_at', 'title', 'body']) {
    const result = await run({ pulls: [{ ...pr, [field]: undefined }] })
    assert.notEqual(result.state, 'success', field)
    assert.equal(result.at, undefined)
  }
})

test('403 和 429 尊重 GitHub 重试时间，限流不写成功时间', async t => {
  const run = github(t)
  const now = Date.now()
  const reset = Math.ceil(now / 1000) + 120
  for (const [endpoint, status, headers, earliest] of [
    ['source', 429, { 'retry-after': '60' }, now + 60000],
    ['timeline', 403, { 'x-ratelimit-remaining': '0', 'x-ratelimit-reset': String(reset) }, reset * 1000]
  ]) {
    const result = await run({ [endpoint]: new Response(null, { status, headers }) })
    assert.equal(result.state, 'limited')
    assert.ok(result.retryAt >= earliest)
    assert.equal(result.at, undefined)
    assert.equal(result.item, undefined)
  }
})

test('重定向、网络错误、请求中止和异常响应都不报告复查成功', async t => {
  const run = github(t)
  for (const options of [
    { source: Response.redirect('https://example.invalid/redirect') },
    { source: new TypeError('offline') }, { pulls: new DOMException('aborted', 'AbortError') },
    { timeline: new Response('unavailable', { status: 503 }) },
    { source: new Response('<html>') }, { timeline: {} }, { pulls: null }
  ]) {
    const result = await run(options)
    assert.equal(result.state, 'error')
    assert.equal(result.at, undefined)
    assert.equal(result.item, undefined)
  }
})

test('过期、缺失、曾有人参与的快照不能靠单次复查变成推荐', async t => {
  const run = github(t)
  for (const patch of [
    { checked_at: ago(37 * 60) }, { checked_at: null }, { stale_source: true },
    { complete: false }, { status: 'confirm', events: [] },
    { status: 'taken', checks: sample.checks.map(c => c.key === 'assignee' ? { ...c, state: 'found' } : c) }
  ]) {
    const row = visibleIssue({ ...sample, ...patch }, Date.now(), 36, repo)
    const result = await run({ row })
    assert.equal(result.item.status, 'confirm')
    assert.equal(result.item.checked_at, row.checked_at)
  }
})

test('A verified assignee survives a partial API outage without a fresh timestamp', async t => {
  const run = github(t)
  for (const status of [429, 503]) {
    const result = await run({patch:{assignees:[{}]}, pulls:new Response(null,{status})})
    assert.equal(result.state, status === 429 ? 'limited' : 'incomplete')
    assert.equal(result.item.status, 'taken')
    assert.equal(check(result.item, 'assignee').state,'found')
    assert.equal(result.item.complete,false)
    assert.equal(result.at, undefined)
  }
})

test('A newer batch controls all metadata and only carries later evidence against a recommendation', () => {
  const result = { ...sample, status:'confirm', reason:'claim' }
  const item = { ...sample, checked_at:ago(3), title:'Updated title' }
  const earlier = { [item.id]:{state:'success',at:fresh,item:result} }
  const merged = carryChecks([item], earlier)[item.id].item
  assert.equal(merged.status, 'confirm')
  assert.equal(merged.title, item.title)
  assert.equal(merged.checked_at, item.checked_at)
  for (const patch of [{status:'taken'}, {complete:false}, {updated_at:ago(0)}, {checked_at:ago(0)}, {url:'other'}]) {
    assert.deepEqual(carryChecks([{...item,...patch}], earlier), {})
  }
  assert.deepEqual(carryChecks([item], {[item.id]:{state:'success',at:fresh,item:sample}}), {})
})

test('A late full run cannot replace a newer verified assignment after partial failure or a later 429', async t => {
  const run = github(t)
  const patch = { assignees:[{type:'User'}], updated_at:fresh }
  const partial = await run({ patch, pulls:new Response(null,{status:503}) })
  const full = await run({ patch })
  const batch = { ...sample, checked_at:ago(3), title:'Fresh title' }
  for (const live of [partial, {...full,state:'limited'}, {...full,state:'error'}]) {
    const kept = carryChecks([batch],{[sample.id]:live})[sample.id]
    assert.equal(kept.item.status, 'taken')
    assert.equal(kept.item.complete, live.item.complete)
    assert.equal(kept.at, live.at)
    assert.equal(kept.item.checked_at, batch.checked_at)
    assert.equal(kept.item.title, batch.title)
  }
  assert.equal(partial.at,undefined)
})

test('ZIP viewer retries from snapshot after a missed comment, then refuses to promote a prior warning', async t => {
  const run = github(t)
  const failed = await run({ patch:newComment, timeline:new Response(null,{status:503}) })
  assert.equal(failed.item.complete,false)
  const signal = new AbortController().signal
  await run({patch:newComment,timeline:[comment]})
  const success = await recheckViewer(failed.item, sample, signal)
  assert.equal(success.state,'success')
  assert.equal(success.item.complete,true)
  assert.equal(success.item.events[0].type,'claim')
  assert.equal(check(success.item,'comments').url,comment.html_url)
  assert.ok(Date.parse(success.at))
  await run()
  assert.equal((await recheckViewer(success.item, sample, signal)).state,'error')
  const prior = {...sample,status:'taken'}
  assert.equal((await recheckViewer(prior, sample, signal)).item.status,'confirm')
})
