import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  snapshotDelayed, applyFilters, eventLabels, issueGroups, mentionedFile, isPractice, workLabel, workLabels, visibleIssue,
  filterIssues, sortIssues, defaults, validateSnapshot, parseRoute, shareable, issueName, readSaved
} from '../utils/issues.ts'
import { translate } from '../utils/locale.ts'

const stamp = '2026-10-01T01:00:00Z'
const baseTime = Date.parse(stamp)
const repo = { id: 'r1', full_name: 'sample/demo', language: 'Python', area: 'Python 工具', url: 'https://github.com/sample/demo' }
const issue = {
  id: 'i1', number: 1, repo_id: 'r1', title: 'Fix the example', labels: ['good first issue'],
  kind: '示例', excerpt:'Source', difficulty:'入门', comments_count:0, checked_at: stamp, created_at: stamp, updated_at: stamp, complete: true,
  status: 'recommended', url: repo.url + '/issues/1',
  checks: ['assignee','pr','comments'].map(key => ({ key, state:'clear', detail:'无' }))
}

test('C12 过期、核查缺失或核查时间不可信不能推荐，保留已知占用', () => {
  const deadline = baseTime + 36 * 3600000
  assert.equal(visibleIssue(issue, deadline, 36).status, 'recommended')
  assert.equal(visibleIssue(issue, deadline + 1000, 36).status, 'confirm')
  for (const patch of [{ checked_at: null }, { checked_at:'bad' }, { complete:false }, { checks:issue.checks.slice(1) }]) {
    assert.equal(visibleIssue({ ...issue, ...patch }, baseTime, 36).status, 'confirm')
  }
  assert.equal(visibleIssue({ ...issue, status:'taken' }, deadline + 1, 36).status, 'taken')
})

test('A06 编号、仓库、语言和标签可复合过滤，默认排除不适用任务', () => {
  const entries = [issue, { ...issue, status:'taken', number:3 }, { ...issue, status:'excluded', number:9 }].map(i => ({...i,repo}))
  function matchIssues(tasks, _repo, q, language, state, order) {
    const rows = filterIssues(tasks, { ...defaults, q, language }, baseTime)
    return sortIssues(rows.filter(row => state === 'all' || row.status === state), order)
  }
  for (const term of ['#1','SAMPLE/', 'first issue', 'fix']) {
    const found = matchIssues(entries, repo, term, 'Python', 'recommended', 'recommended')
    assert.deepEqual(found.map(x => x.number), [1])
  }
  assert.equal(matchIssues(entries, repo, '', 'Rust', 'all', 'created').length, 0)
  assert.deepEqual(matchIssues(entries, repo, '', '', 'all', 'recommended').map(x => x.number), [1,3])
  assert.deepEqual(matchIssues(entries, repo, '', '', 'all', 'created').map(x => x.number), [3,1])
})

test('静态读取拒绝混批、错误仓库和非 GitHub 证据链接', () => {
  const meta = { batch_id:'a', generated_at:stamp, ttl_hours:36, issue_count:1 }
  const repos = { batch_id:'a', items:[repo] }
  const rows = { batch_id:'a', items:[issue] }
  assert.equal(validateSnapshot(meta,repos,rows).repoMap.get(repo.id).id,'r1')
  assert.throws(() => validateSnapshot(meta,repos,{...rows,batch_id:'b'}))
  for (const patch of [{repo_id:'r2'}, {url:'https://example.org/issues/1'}, {checks:[{key:'pr',url:'javascript:alert(1)'}]}]) {
    assert.throws(() => validateSnapshot(meta, repos, { ...rows, items:[{...issue,...patch}] }))
  }
})

test('A01 双仓同号独立、聚合文件联接与失效源降级', () => {
  const meta = { batch_id:'t', generated_at:stamp, ttl_hours:36, issue_count:2, repository_count:2 }
  const second = { ...repo, id:'r2', full_name:'sample/second', url:'https://github.com/sample/second', refresh_status:'stale' }
  const other = { ...issue, repo_id:'r2', id:'i2', url:second.url + '/issues/1' }
  const batch = items => ({ batch_id:'t', items })
  const data = validateSnapshot(meta,batch([repo,second]),batch([issue,other]))
  assert.equal(data.repoMap.size, 2)
  assert.notEqual(issueName(repo,issue),issueName(second,other))
  assert.throws(() => validateSnapshot(meta,batch([repo,second]),batch([issue,issue])))
  assert.equal(visibleIssue(other,baseTime,36,second).status, 'confirm')
  assert.equal(visibleIssue({...other, status:'taken'},baseTime,36,second).status, 'taken')
  assert.equal(visibleIssue({...issue, stale_source:true},baseTime,36,repo).status, 'confirm')
})

test('A07 URL 保留六维筛选、仓库名与跨库编号，时间范围按创建时间', () => {
  const route = {
    ...defaults, q:'#1', language:'Python', kind:'示例', area:'Python 工具',
    difficulty:'入门', age:'1', repo:'sample/demo', state:'recommended', issue:'sample/demo#1', order:'updated'
  }
  assert.deepEqual(parseRoute(shareable(route)),route)
  assert.equal(shareable(defaults),'')
  assert.deepEqual(parseRoute('?repo=..&order=x&age=no&state=bad&view=other'),defaults)
  const rows = [{ ...issue,repo }]
  assert.equal(filterIssues(rows,route,baseTime+86400000).length,1)
  assert.equal(filterIssues(rows,route,baseTime+86400001).length,0)
  for (const name of ['kind','language','area','difficulty','repo','q']) {
    assert.equal(filterIssues(rows,{...route,[name]:'zzz'},baseTime).length,0)
  }
})

test('A07 推荐遵循先状态、后入门/复现依据，同仓交错且纯时间排序可用', () => {
  const rows = [
    { ...issue,repo,number:4 }, { ...issue,repo,number:3,has_repro:true },
    { ...issue,repo:{...repo,full_name:'sample/second'},repo_id:'r2',number:2 },
    { ...issue,repo,number:5,status:'taken',difficulty:'首次贡献' },
    { ...issue,repo,number:1,status:'confirm' }
  ]
  assert.deepEqual(sortIssues(rows,'recommended').map(i => i.number),[3,2,4,1,5])
  assert.deepEqual(sortIssues(rows,'updated').map(i => i.number),[5,4,3,2,1])
  assert.deepEqual(rows.map(i => i.number),[4,3,2,5,1])
})

test('Task hints come only from source filenames in the public excerpt', () => {
  assert.equal(mentionedFile({excerpt:'See tests/cli_test.py:45 for the expected output'}), 'tests/cli_test.py')
  assert.equal(mentionedFile({excerpt:'No file was specified.'}), undefined)
  assert.equal(mentionedFile({excerpt:'Visit https://example.com/file.js or read docs.md'}), undefined)
  assert.equal(mentionedFile({excerpt:'file.js.map'}), undefined)
})

test('A07 收藏恢复拒绝非 GitHub 地址和无效存储', () => {
  const row = { type:'issue', id:issue.id, url:issue.url, title:issue.title }
  const saved = JSON.stringify([row, { ...row,url:'https://github.com.evil.invalid/test' }, { ...row,url:'javascript:alert(1)' }])
  assert.deepEqual(readSaved(saved),[row])
  assert.deepEqual(readSaved('not json'),[])
})

test('S10 编程实践按工作内容匹配，旧快照和未知类别不得被当成代码任务', () => {
  const rows = [...Object.keys(workLabels), undefined].map((work_type, number) => ({
    ...issue, repo, work_type, number, kind:'Bug'
  }))
  const practice = parseRoute('?practice=1&kind=Bug&language=Python')
  assert.deepEqual(parseRoute(shareable(practice)), practice)
  assert.deepEqual(filterIssues(rows, practice, baseTime).map(i => i.work_type), ['code','test','tooling'])
  assert.equal(filterIssues(rows, parseRoute('?work=unknown'), baseTime).length, 2)
  assert.equal(workLabel(), workLabels.unknown)
  assert.equal(isPractice(undefined), false)
  const tooling = applyFilters(practice, { work:'tooling' })
  assert.equal(tooling.practice, '1')
  assert.deepEqual(filterIssues(rows, tooling, baseTime).map(i => i.work_type), ['tooling'])
  const docs = applyFilters(tooling, { work:'docs' })
  assert.equal(docs.practice, '')
  assert.deepEqual(applyFilters(docs, { practice:'1' }), practice)
  assert.deepEqual(parseRoute('?work=content&practice=1'), { ...defaults, work:'content' })
  assert.deepEqual(parseRoute('?work=toString&practice=0'), defaults)
})

test('S10 状态优先，同一状态下优先展示编程并交错仓库，纯时间排序不分类型', () => {
  const rows = [
    { ...issue, repo, number:6, work_type:'docs', difficulty:'首次贡献' },
    { ...issue, repo, number:5, work_type:'test' },
    { ...issue, repo, number:4, work_type:'code' },
    { ...issue, repo, number:3, work_type:'tooling', repo_id:'r2' },
    { ...issue, repo, number:2, work_type:'content', status:'confirm' },
    { ...issue, repo, number:1, work_type:'code', status:'confirm' }
  ]
  assert.deepEqual(sortIssues(rows,'recommended').map(i => i.number), [5,3,4,6,1,2])
  for (const order of ['created','updated']) {
    assert.deepEqual(sortIssues(rows,order).map(i => i.number), [6,5,4,3,2,1])
  }
  const stale = visibleIssue(rows[1], baseTime+37*3600000, 36)
  assert.equal(stale.status, 'confirm')
  assert.equal(stale.work_type, 'test')
  const checks = issue.checks.map(c => c.key === 'comments' ? { ...c, state:'found' } : c)
  assert.equal(visibleIssue({ ...rows[1], checks }, baseTime, 36).status, 'confirm')
})

test('S10 模板折叠尊重仓库、状态和工作内容，不改变原始计数或筛选后的独立任务', () => {
  const template = { ...issue, repo, template_key:'guide', work_type:'content' }
  const rows = [
    template, { ...template, id:'i2', repo_id:'r2' }, { ...template, id:'i3', status:'taken' },
    { ...template, id:'i4', work_type:'docs' }, { ...template, id:'i5', number:5 },
    { ...template, id:'i6', template_key:null }, { ...template, id:'i7', template_key:null }
  ]
  const { groups, membership } = issueGroups(rows)
  assert.equal(groups.size, 1)
  assert.deepEqual([...membership.keys()], ['i1','i5'])
  assert.deepEqual(groups.get(membership.get('i5')), [rows[0], rows[4]])
  assert.equal(rows.length, 7)
  const filtered = filterIssues(rows, { ...defaults, q:'#5' }, baseTime)
  assert.deepEqual(filtered, [rows[4]])
  assert.equal(issueGroups(filtered).groups.size, 0)
})

test('S10 快照验证工作类型和限量的 GitHub 事件，双语文案覆盖所有类别', () => {
  const event = { type:'claim', at:stamp, url:issue.url + '#issuecomment-101' }
  const meta = { batch_id:'a', generated_at:stamp, ttl_hours:36, issue_count:1 }
  const validate = patch => validateSnapshot(meta, { batch_id:'a', items:[repo] }, {
    batch_id:'a', items:[{ ...issue, work_type:'code', template_key:null, events:[event], ...patch }]
  })
  assert.deepEqual(validate({}).issues[0].events, [event])
  const pr = { type:'pr_possible', at:stamp, url:repo.url + '/pull/222' }
  assert.deepEqual(validate({events:[event,pr]}).issues[0].events, [event,pr])
  for (const patch of [
    { work_type:'__proto__' }, { template_key:42 }, { events:null }, { events:Array(9).fill(event) },
    { events:[{ ...event, type:'other' }] }, { events:[{ ...event, at:'tomorrow' }] },
    { events:[{ ...event, at:'2026-10-01' }] }, { events:[{ ...event, url:repo.url }] },
    { events:[event,{ ...pr, at:'2026-01-01T00:00:00Z' }] },
    { events:[{ ...event, url:repo.url+'/issues/2#issuecomment-101' }] },
    { events:[{ ...event, url:'https://github.com.evil.invalid/x' }] },
    { events:[{ ...event, url:'javascript:alert(1)' }] }
  ]) assert.throws(() => validate(patch))
  for (const label of Object.values({ ...workLabels, ...eventLabels })) {
    assert.doesNotMatch(translate(label), /[\u4e00-\u9fff]|Please check the source/)
  }
  assert.match(translate('PR #12 可能在处理同一任务，请核实'), /PR #12 may/)
  assert.match(translate('PR #13 只涉及部分工作，请核实剩余范围'), /PR #13 covers only part/)
  assert.match(translate('PR #10 提及此任务，关联程度待确认。PR 时间线未查完'), /PR timeline/)
  assert.match(translate('仓库尚待分诊或设计确认，请先询问维护者'), /Triage/)
  assert.match(translate('任务说明不足，请先确认具体改动和验收方式'), /acceptance criteria/)
  assert.match(translate('需要特定设备或前置改动，请先核实开发条件'), /hardware/)
})

test('90-minute batch warning does not revoke a fresh recommendation', () => {
  assert.equal(snapshotDelayed(stamp, baseTime + 90*60000), false)
  assert.equal(snapshotDelayed(stamp, baseTime + 90*60000 + 1), true)
  assert.equal(visibleIssue(issue, baseTime + 91*60000, 36, repo).status,'recommended')
})
