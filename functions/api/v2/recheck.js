import { onRequestGet as snapshot } from './snapshot.js'
import { recheckIssue } from '../../../utils/recheck.ts'

const error = status => Response.json({ state: 'error' }, { status, headers: { 'Cache-Control': 'no-store' } })

// Never forward visitor headers, cookies, URLs or credentials. The caller can
// select only a stable issue ID from the current public batch.
async function github(url, { signal }) {
  return fetch(url, {
    headers: { 'User-Agent': 'First-Issue-Radar/0.2.2', Accept: 'application/vnd.github+json' },
    redirect: 'manual', signal, cf: { cacheTtl: 0 }
  })
}

export async function onRequestGet({ request, waitUntil }) {
  const url = new URL(request.url)
  const id = url.searchParams.get('id')
  if (!id || !/^[a-zA-Z0-9+/=_-]{1,128}$/.test(id) || url.searchParams.size !== 1) return error(400)
  try {
    const response = await snapshot()
    if (!response.ok) return error(503)
    const { metadata, issues, repositories } = await response.json()
    const batch = metadata.batch_id
    if (!batch || batch !== issues.batch_id || batch !== repositories.batch_id) return error(503)
    const item = issues.items.find(i => i.id === id)
    if (!item || item.status === 'excluded') return error(404)
    const repo = repositories.items.find(r => r.id === item.repo_id)
    if (!repo) return error(503)

    const cache = globalThis.caches?.default
    const key = new URL('/api/v2/recheck', url.origin)
    key.searchParams.set('batch', batch)
    key.searchParams.set('id', id)
    const cached = await cache?.match(key.href)
    if (cached) return new Response(cached.body, { headers: { 'Cache-Control':'no-store', 'Content-Type':'application/json' } })
    const result = await recheckIssue({ ...item, repo }, AbortSignal.timeout(14000), github)
    if (result.state === 'error') return error(503)
    // Never include the repository, unfiltered issue content or raw API results.
    const i = result.item
    const delta = i && {
      id, status:i.status, reason:i.reason, updated_at:i.updated_at, comments_count:i.comments_count,
      complete:i.complete, checks:i.checks, events:i.events ?? []
    }
    const body = { ...result, item:delta, batch }
    if (cache && result.state === 'success') {
      waitUntil(cache.put(key.href, Response.json(body, { headers: { 'Cache-Control':'public, max-age=30' } })))
    }
    return Response.json(body, { status:result.state === 'limited' ? 429 : 200, headers: { 'Cache-Control':'no-store' } })
  } catch { return error(503) }
}
