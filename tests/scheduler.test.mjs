import {test} from 'node:test'
import assert from 'node:assert/strict'
import scheduler, {run} from '../scheduler/index.mjs'

const workflow = 'https://api.github.com/repos/NeverBeforr/first-issue-radar/actions/workflows/refresh.yml'
const source = 'https://raw.githubusercontent.com/NeverBeforr/first-issue-radar/pulse-data/snapshot.json'
const site = 'https://first-issue-radar.pages.dev/api/v2/snapshot'
const env = {GH_DISPATCH_TOKEN:'test-only-marker'}
const at = min => Date.UTC(2026,11,31,0,min)
const record = (min,status='completed',conclusion='success') => ({
  created_at:new Date(at(min)).toISOString(), id:12, status, conclusion
})
function snapshot(min=17, batch='a'.repeat(32)) {
  return {
    metadata:{batch_id:batch, generated_at:new Date(at(min)).toISOString(),
      repository_count:1,issue_count:1,checked_count:1,successful_repos:1,failed_repos:0,stale_repos:0},
    issues:{batch_id:batch,items:[{}]},repositories:{batch_id:batch,items:[{}]}
  }
}
function network(t, {runs=[], list, dispatch, raw=snapshot(), web=snapshot()}={}) {
  const calls = []
  t.mock.method(globalThis,'fetch',async (url,options) => {
    calls.push(url)
    assert.equal(options.redirect,'manual')
    if (url === site || url === source) {
      assert.equal(options.headers,undefined)
      const response = url === site ? web : raw
      return response instanceof Response ? response : Response.json(response)
    }
    assert.equal(options.headers.Authorization,'Bearer ' + env.GH_DISPATCH_TOKEN)
    if (url === workflow+'/runs?branch=main&per_page=10') return list ?? Response.json({workflow_runs:runs})
    assert.equal(url,workflow+'/dispatches')
    assert.equal(options.method,'POST')
    assert.deepEqual(JSON.parse(options.body),{ref:'main'})
    if (dispatch instanceof Error) throw dispatch
    return dispatch ?? Response.json({workflow_run_id:73})
  })
  return calls
}
test('no public handler and no dispatch without credentials or for late ticks',async t => {
  const calls=network(t)
  assert.equal(scheduler.fetch,undefined)
  await assert.rejects(run(at(15),{},at(15)),/missing-secret/)
  for(const [m,n] of [[15,25],[25,36],[20,20],[15,10],[35,60]]) {
    await assert.rejects(run(at(m),env,at(n)),/outside-trigger-window/)
  }
  assert.deepEqual(calls,[])
})
test('dispatch to main on :15 and compensate only on missing run at :25',async t => {
  const runs=[record(-44)]
  const calls=network(t,{runs})
  assert.deepEqual(await run(at(15),env,at(15)),{outcome:'dispatched',id:73})
  runs.unshift(record(15))
  assert.equal((await run(at(25),env,at(25))).outcome,'already-ran')
  assert.equal(calls.filter(x=>x.endsWith('dispatches')).length,1)
  runs.length=0
  assert.equal((await run(at(25),env,at(26))).outcome,'compensated')
})
test('existing queue, running manual job and unsuccessful run do not create another scan',async t => {
  const runs=[]
  const calls=network(t,{runs})
  for(const status of ['queued','in_progress','pending','requested','waiting']) {
    runs[0]=record(-2,status,null)
    assert.equal((await run(at(25),env,at(25))).outcome,'already-running')
  }
  for (const conclusion of ['failure','cancelled','timed_out']) {
    runs[0]=record(15,'completed',conclusion)
    await assert.rejects(run(at(25),env,at(25)),/run-not-successful/)
  }
  assert.ok(calls.every(x=>!x.endsWith('dispatches')))
})
test('a rejected or invalid run list fails closed',async t => {
  for(const list of [Response.redirect('https://example.invalid'),new Response('denied',{status:403}),
      Response.json({workflow_runs:[{}]}),Response.json({})]) {
    const calls=network(t,{list})
    await assert.rejects(run(at(15),env,at(15)))
    assert.equal(calls.length,1)
    t.mock.restoreAll()
  }
})
test('unknown dispatch result is not immediately retried or exposed in logs',async t => {
  const calls=network(t,{dispatch:new Error(env.GH_DISPATCH_TOKEN)})
  const msg=[]
  t.mock.method(Date,'now',()=>at(15))
  t.mock.method(console,'error',s=>msg.push(s))
  let noRetry=false
  await assert.rejects(scheduler.scheduled({scheduledTime:at(15),noRetry(){noRetry=true}},env),/upstream-error/)
  assert.ok(noRetry)
  assert.equal(calls.length,2)
  assert.doesNotMatch(JSON.stringify(msg),/test-only-marker/)
})
test('35 minutes past the hour checks the actual public batch without a token or a POST',async t => {
  const calls=network(t)
  assert.equal((await run(at(35),{},at(35))).outcome,'verified')
  assert.deepEqual(calls,[source,site])
})
test('stale source, failed edge and split batches are reported without re-collecting',async t=>{
  const split=snapshot()
  split.issues.batch_id='b'.repeat(32)
  for(const setup of [{raw:snapshot(14)}, {raw:snapshot(50)}, {web:snapshot(17,'b'.repeat(32))},
      {web:split}, {raw:{}}, {web:new Response(null,{status:503})}]) {
    const calls=network(t,setup)
    await assert.rejects(run(at(35),env,at(35)))
    assert.ok(calls.every(url=>url===source || url===site))
    t.mock.restoreAll()
  }
})
