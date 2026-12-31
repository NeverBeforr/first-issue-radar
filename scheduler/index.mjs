// Scheduled-only Worker. No HTTP route, no user-controlled destinations.
const workflow = 'https://api.github.com/repos/NeverBeforr/first-issue-radar/actions/workflows/refresh.yml'
const data = 'https://raw.githubusercontent.com/NeverBeforr/first-issue-radar/pulse-data/snapshot.json'
const site = 'https://first-issue-radar.pages.dev/api/v2/snapshot'
const minute = 60_000
const hour = 60 * minute

// Do not include upstream bodies, request headers or thrown messages in logs.
class Failure extends Error {}
async function request(url, init = {}) {
  const res = await fetch(url, {
    ...init, redirect: 'manual', signal: AbortSignal.timeout(12_000), cf: { cacheTtl: 0 }
  })
  if (!res.ok) throw new Failure('http-' + res.status)
  return res
}

async function actions(token, dispatch) {
  if (!token) throw new Failure('missing-secret')
  const headers = {
    Authorization: 'Bearer ' + token, Accept: 'application/vnd.github+json',
    'User-Agent': 'First-Issue-Radar-Scheduler', 'X-GitHub-Api-Version': '2026-03-10'
  }
  if (dispatch) {
    const response = await request(workflow + '/dispatches', {
      method: 'POST', headers: { ...headers, 'Content-Type': 'application/json' },
      body: JSON.stringify({ref:'main'})
    })
    if (response.status === 204) return null
    const run = await response.json()
    if (!Number.isSafeInteger(run?.workflow_run_id)) throw new Failure('unconfirmed-dispatch')
    return run.workflow_run_id
  }
  const result = await request(workflow + '/runs?branch=main&per_page=10', {headers})
  const { workflow_runs: runs } = await result.json()
  if (!Array.isArray(runs) || runs.some(r => !r || !Number.isSafeInteger(r.id) ||
      typeof r.status !== 'string' || !Number.isFinite(Date.parse(r.created_at)))) throw new Failure('invalid-runs')
  return runs
}

// Read the metadata prefix of the packed data branch without decoding two full
// issue lists. The website response below is checked end-to-end.
async function sourceMetadata() {
  const response = await request(data)
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let head = ''
  try {
    while (head.length < 4096) {
      const { value, done } = await reader.read()
      if (done) break
      head += decoder.decode(value.subarray(0, 4096), {stream:true})
      const end = head.search(/,"(?:repositories|issues)":\{/)
      if (end >= 0) return JSON.parse(head.slice(0, end) + '}').metadata
    }
    throw new Failure('invalid-source')
  } finally {
    await reader.cancel()
  }
}

async function verify(start, now) {
  const source = await sourceMetadata()
  const timestamp = Date.parse(source?.generated_at)
  if (!/^[a-f0-9]{32}$/.test(source?.batch_id) || !Number.isFinite(timestamp) ||
      timestamp < start || timestamp > now + minute) throw new Failure('missing-publication')
  const {metadata, issues, repositories} = await (await request(site)).json()
  if (metadata?.batch_id !== source.batch_id || metadata.generated_at !== source.generated_at ||
      issues?.batch_id !== source.batch_id || repositories?.batch_id !== source.batch_id ||
      !Array.isArray(issues.items) || issues.items.length !== source.issue_count ||
      !Array.isArray(repositories.items) || repositories.items.length !== source.repository_count ||
      !source.checked_count || !source.successful_repos) throw new Failure('site-batch-mismatch')
  return {outcome:'verified', batch:source.batch_id, generated:source.generated_at,
    checked:source.checked_count, failedRepos:source.failed_repos, staleRepos:source.stale_repos}
}

export async function run(scheduledTime, env, now = Date.now()) {
  const tick = new Date(scheduledTime).getUTCMinutes()
  const start = Math.floor(scheduledTime / hour) * hour + 15 * minute
  if (![15,25,35].includes(tick) || !Number.isFinite(now) ||
      now < scheduledTime - minute || now >= scheduledTime + 10 * minute) {
    throw new Failure('outside-trigger-window')
  }
  if (tick === 35) return verify(start, now)
  const runs = await actions(env.GH_DISPATCH_TOKEN, false)
  const active = runs.find(r => r.status !== 'completed')
  if (active) return {outcome:'already-running', id:active.id}
  const current = runs.find(r => Date.parse(r.created_at) >= start)
  if (current) {
    if (current.conclusion !== 'success') throw new Failure('run-not-successful')
    return {outcome:'already-ran', id:current.id}
  }
  // Only the :25 tick may compensate for a lost :15 dispatch. An uncertain
  // POST is never repeated here. GitHub also gates collection under a serial lock.
  const id = await actions(env.GH_DISPATCH_TOKEN, true)
  return {outcome:tick === 15 ? 'dispatched' : 'compensated', id}
}

export default {
  async scheduled(controller, env) {
    controller.noRetry?.()
    const scheduled = controller.scheduledTime
    try {
      console.log(JSON.stringify({scheduled,...await run(scheduled, env)}))
    } catch (error) {
      const outcome = error instanceof Failure ? error.message : 'upstream-error'
      console.error(JSON.stringify({scheduled, outcome}))
      throw new Error(outcome)
    }
  }
}
