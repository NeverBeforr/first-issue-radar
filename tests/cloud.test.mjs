import { test } from 'node:test'
import assert from 'node:assert/strict'
import { onRequestGet } from '../functions/api/snapshot.js'
import { onRequestGet as current } from '../functions/api/v2/snapshot.js'
import { onRequestGet as live } from '../functions/api/v2/recheck.js'
import { loadSnapshot, recheckPublished } from '../utils/issues.ts'

const sample = {
  metadata: { batch_id: 'a', generated_at: '2026-12-29T15:00:00Z', ttl_hours: 36, issue_count: 1 },
  repositories: { batch_id: 'a', items: [{ id: 'r', full_name: 'demo/tool', url: 'https://github.com/demo/tool' }] },
  issues: { batch_id: 'a', items: [{
    id: 'i', repo_id: 'r', number: 3, title: 'Demo', status: 'recommended', labels: [], checks: [],
    url: 'https://github.com/demo/tool/issues/3'
  }] }
}

test('Pages always requests a single fixed public URL and returns a safe error on failure', async t => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json(sample))
  const res = await onRequestGet()
  assert.equal(res.status, 200)
  assert.deepEqual(await res.json(), sample)
  const [url, options] = fetch.mock.calls[0].arguments
  assert.equal(url, 'https://raw.githubusercontent.com/NeverBeforr/first-issue-radar/pulse-data/snapshot.json')
  assert.equal(options.headers, undefined)
  assert.equal(options.redirect, 'manual')
  fetch.mock.mockImplementation(async () => new Response(null, {status:302, headers:{Location:'https://example.invalid/'}}))
  assert.equal((await onRequestGet()).status, 503)
  fetch.mock.mockImplementation(async () => new Response('unavailable', {status: 404}))
  assert.equal((await onRequestGet()).status, 503)
  assert.equal((await current()).status, 503)
})

test('Both endpoints read one current batch, older viewers get only familiar fields', async t => {
  const full = structuredClone(sample)
  Object.assign(full.issues.items[0], { work_type: 'code', template_key: null, events: [] })
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json(full))
  assert.deepEqual(await (await current()).json(), full)
  const projected = await onRequestGet()
  assert.equal(projected.headers.get('cache-control'), 'no-store')
  assert.deepEqual(await projected.json(), sample)
  assert.equal(fetch.mock.calls.length, 2)
  fetch.mock.mockImplementation(async () => new Response('<html>'))
  assert.equal((await onRequestGet()).status, 503)
})

test('A → B → 503: never resurrect a removed repository from static deployment A', async t => {
  globalThis.location = { hostname: 'example.pages.dev' }
  t.after(() => { delete globalThis.location })
  const latest = structuredClone(sample)
  latest.metadata.batch_id = latest.repositories.batch_id = latest.issues.batch_id = 'b'
  latest.repositories.items[0] = { id:'r2', full_name:'new/repo', url:'https://github.com/new/repo' }
  Object.assign(latest.issues.items[0], { id:'i2', repo_id:'r2', url:'https://github.com/new/repo/issues/3' })
  let response = latest
  const calls = []
  t.mock.method(globalThis, 'fetch', async url => {
    calls.push(url)
    if (url === '/api/v2/snapshot') {
      return response ? Response.json(response) : new Response('down', {status:503})
    }
    return Response.json(sample[url.slice(6, -5)])
  })
  const fresh = await loadSnapshot()
  assert.equal(fresh.repoMap.has('r1'), false)
  assert.equal(fresh.repoMap.has('r2'), true)
  response = null
  await assert.rejects(loadSnapshot())
  response = {...sample, metadata:latest.metadata}
  await assert.rejects(loadSnapshot())
  assert.deepEqual(calls, Array(3).fill('/api/v2/snapshot'))
})

function liveRequest(query) {
  return {request:new Request('https://example.pages.dev/api/v2/recheck?' + query,
    {headers:{ cookie:'private-data', authorization:'visitor-data' }}), waitUntil:p=>p}
}

test('The edge only looks up stable IDs in the current batch and ignores visitor headers', async t => {
  const data = structuredClone(sample)
  const repo = data.repositories.items[0]
  const item = data.issues.items[0]
  Object.assign(item, {updated_at:'2026-12-10T00:00:00Z', comments_count:0, complete:true, reason:'ok',
    checks:['assignee','comments','pr'].map(key=>({key,state:'clear',detail:'ok'}))})
  const calls = []
  const path = 'https://api.github.com/repos/demo/tool/issues/3'
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push([url,options])
    if (url.startsWith('https://raw.githubusercontent.com/')) return Response.json(data)
    if (url === path) return Response.json({node_id:'i', html_url:item.url, number:3, state:'open',
      url:path, updated_at:'2026-12-10T01:00:00Z', comments:1, locked:false, assignees:[]})
    if (url === path + '/timeline?per_page=100') return Response.json([{event:'commented', id:8, body:'Please assign it to me, private-note.',
      user:{type:'User', login:'private-name'}, author_association:'NONE', created_at:'2026-12-10T01:00:00Z', html_url:item.url+'#issuecomment-8'}])
    if (url === 'https://api.github.com/repos/demo/tool/pulls?state=open&sort=updated&direction=desc&per_page=100') return Response.json([])
    throw new Error('Unexpected request')
  })
  for (const bad of ['id=https://example.org', 'id=i&id=j', 'id=i&repo=demo/tool', 'id=']) {
    assert.equal((await live(liveRequest(bad))).status,400)
  }
  assert.equal(calls.length,0)
  assert.equal((await live(liveRequest('id=missing'))).status,404)
  assert.equal(calls.length,1)
  const response = await live(liveRequest('id=i'))
  assert.equal(response.status,200)
  assert.equal(response.headers.get('cache-control'),'no-store')
  const result = await response.json()
  assert.equal(result.batch,'a')
  assert.equal(result.item.status,'confirm')
  assert.equal(result.item.events[0].type,'claim')
  assert.equal(calls.length,5)
  assert.doesNotMatch(JSON.stringify([result,calls]), /visitor-data|private-/)
  assert.ok(calls.every(([,o])=>o.redirect==='manual'))
  assert.equal(result.item.title,undefined)
  assert.equal(result.item.repo,undefined)
  assert.equal(repo.url,'https://github.com/demo/tool')
  data.metadata.batch_id='other'
  assert.equal((await live(liveRequest('id=i'))).status,503)
  assert.equal(calls.length,6)
})

test('The hosted viewer rejects mixed batches, cross-issue updates and invalid links', async t => {
  const row = { ...sample.issues.items[0], complete:true, comments_count:0, updated_at:'2026-12-01', reason:'ok',
    checks:['assignee','comments','pr'].map(key=>({key,state:'clear',detail:'ok'})), events:[] }
  const controller = new AbortController()
  let body = { batch:'a', state:'success', at:new Date().toISOString(), item:row }
  let status = 200
  t.mock.method(globalThis, 'fetch', async url => {
    assert.equal(url,'/api/v2/recheck?id=i')
    return Response.json(body,{status})
  })
  const check = (r=row) => recheckPublished(r,'a',controller.signal)
  assert.equal((await check()).item.status,'recommended')
  assert.equal((await check({...row,status:'taken'})).item.status,'confirm')
  for (const patch of [{id:'other'}, {updated_at:'2024-01-01'}, {events:[{type:'claim',at:'2026-12-30T00:00:00Z',url:'https://evil.invalid'}]}]) {
    body.item = {...row,...patch}
    assert.equal((await check()).state,'error')
  }
  body.item=row
  body.batch='b'
  assert.equal((await check()).batchChanged,true)
  status=429
  body={state:'limited'}
  assert.equal((await check()).state,'limited')
})
