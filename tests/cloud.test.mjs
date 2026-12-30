import { test } from 'node:test'
import assert from 'node:assert/strict'
import { onRequestGet } from '../functions/api/snapshot.js'
import { onRequestGet as current } from '../functions/api/v2/snapshot.js'
import { loadSnapshot } from '../utils/issues.ts'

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
