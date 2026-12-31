// Run after npm run generate && npm run preview. Browser traffic stays local.
import { chromium } from 'playwright'
import { strict as assert } from 'node:assert'
import { mkdirSync, readFileSync } from 'node:fs'

const url = 'http://127.0.0.1:4184/'
const dir = '.local/scheduler-v022'
mkdirSync(dir, { recursive: true })
const data = file => JSON.parse(readFileSync('.output/public/data/' + file + '.json', 'utf8'))
const { items } = data('issues')
const meta = data('metadata')
const repos = data('repositories').items
const nameOf = item => repos.find(r => item.repo_id === r.id).full_name
const keyOf = item => nameOf(item) + '#' + item.number
const repo = repos.find(r => r.contributing_url && r.issue_count) ?? repos[0]
const errors = []
const b = await chromium.launch()
async function localContext() {
  const ctx = await b.newContext({ viewport: { width: 1440, height: 1080 }, serviceWorkers: 'block' })
  ctx.setDefaultTimeout(6000)
  // Explicit page mocks and the navigation capture below take precedence.
  await ctx.route(u => u.origin !== new URL(url).origin, route => {
    errors.push('Unexpected external request to ' + new URL(route.request().url()).origin)
    return route.abort()
  })
  return ctx
}
const context = await localContext()
let clicked
await context.route('https://github.com/**', route => {
  clicked = route.request().url()
  return route.fulfill({ status: 200, body: 'Navigation target captured' })
})
try {
  const p = await context.newPage()
  p.on('pageerror', err => errors.push(err.message))
  const entries = p.locator('.entry')
  const tabs = p.locator('.tabs button')
  const search = p.getByRole('searchbox')
  const expected = items.filter(i => i.status !== 'excluded')
  assert.ok(expected.length)
  await p.clock.install({ time: new Date(meta.generated_at) })
  await p.goto(url)
  await entries.first().waitFor()
  assert.match(await p.title(), /^First Issue Radar/)
  assert.equal(await p.locator('.brand').innerText(), 'First Issue Radar')
  assert.equal(await p.locator('.tools a').getAttribute('href'), 'https://github.com/NeverBeforr/first-issue-radar')
  const expand = async () => {
    const toggle = p.locator('[data-expand-all][aria-expanded=false]')
    if (await toggle.count()) await toggle.click()
  }
  assert.equal(Number(await tabs.first().locator('small').innerText()), expected.length)
  if (await p.locator('[data-group-toggle]').count()) {
    const folded = await entries.count()
    assert.ok(folded < expected.length)
    await p.locator('[data-group-toggle]').first().click()
    assert.ok(await entries.count() > folded)
  }
  await expand()
  assert.equal(await entries.count(), expected.length)
  if (await p.locator('[data-expand-all]').count()) await p.locator('[data-expand-all]').click()
  const checkWidth = async () => assert.equal(await p.evaluate(() =>
    document.documentElement.scrollWidth <= innerWidth), true)
  await checkWidth()
  await p.screenshot({ path: dir + '/desktop.png' })
  const technical = expected.filter(i => ['code', 'test', 'tooling'].includes(i.work_type))
  const practice = p.locator('button[data-practice]')
  await practice.press('Space')
  assert.equal(await practice.getAttribute('aria-checked'), 'true')
  assert.equal(new URL(p.url()).searchParams.get('practice'), '1')
  await expand()
  assert.equal(await entries.count(), technical.length)
  await p.locator('button[data-state=recommended]').click()
  const coding = technical.filter(i => i.status === 'recommended')
  await expand()
  assert.equal(await entries.count(), coding.length)
  if (coding.length) {
    await p.reload()
    await entries.first().waitFor()
    await expand()
    assert.deepEqual((await entries.evaluateAll(ns => ns.map(n => n.dataset.repo+'#'+n.dataset.number))).sort(), coding.map(keyOf).sort())
    const n = new Set(coding.map(i => i.repo_id)).size
    assert.equal(new Set(await entries.evaluateAll((ns, n) => ns.slice(0,n).map(x => x.dataset.repo), n)).size, n)
    await p.screenshot({ path: dir + '/practice.png' })
  }
  await p.goto(url)
  await entries.first().waitFor()
  await p.getByRole('button', { name: '筛选说明' }).click()
  assert.equal(await p.locator('dialog.help a').first().getAttribute('href'),
    'https://github.com/NeverBeforr/first-issue-radar/issues/new')
  assert.ok((await p.locator('dialog.help').innerText()).includes('核查'))
  await p.keyboard.press('Escape')
  await p.goto(url + '?lang=en&view=repos')
  await p.locator('html[lang=en] .repo-card').first().waitFor()
  assert.match(await p.title(), /First Issue Radar · Find a good first issue on GitHub/)
  assert.equal(new URL(p.url()).searchParams.get('view'), 'repos')
  assert.equal(new URL(p.url()).searchParams.has('lang'), false)
  await p.locator('[data-locale]').click()
  await p.goto(url)
  await entries.first().waitFor()
  assert.equal(await p.locator('html').getAttribute('lang'), 'zh-CN')
  const sample = expected.find(i => i.status === 'recommended'
    && Date.parse(meta.generated_at) - Date.parse(i.created_at) < 29*86400000) ?? expected[0]
  const targetRepo = repos.find(r => r.id === sample.repo_id)
  await p.locator('[data-filters]').click()
  const settings = { language:targetRepo.language, kind:sample.kind, area:targetRepo.area, difficulty:sample.difficulty }
  if (sample.work_type) settings.work = sample.work_type
  if (Date.parse(meta.generated_at) - Date.parse(sample.created_at) < 29*86400000) settings.age = '30'
  for (const [key, value] of Object.entries(settings))
    await p.locator('select[name="'+key+'"]').selectOption(value)
  await p.locator('[data-apply]').click()
  await p.locator('button[data-state="'+sample.status+'"]').click()
  await p.locator('select[name=order]').selectOption('created')
  const shared = p.url()
  await expand()
  const selectedIds = await entries.evaluateAll(nodes => nodes.map(x => x.dataset.repo+'#'+x.dataset.number))
  assert.ok(selectedIds.includes(keyOf(sample)))
  for (const [key,value] of Object.entries(settings)) assert.equal(new URL(shared).searchParams.get(key), value)
  await p.reload()
  await entries.first().waitFor()
  await expand()
  assert.deepEqual(await entries.evaluateAll(nodes => nodes.map(x => x.dataset.repo+'#'+x.dataset.number)), selectedIds)
  await p.screenshot({path:dir+'/filtered.png'})
  await p.keyboard.press('/')
  assert.ok(await search.evaluate(el => el === document.activeElement))
  await search.fill('no_result_00000000')
  await p.getByText('重置条件').click()
  await expand()
  assert.equal(await entries.count(), expected.length)
  for (const [index, status] of ['recommended', 'confirm', 'taken'].entries()) {
    await tabs.nth(index + 1).click()
    await expand()
    assert.equal(await entries.count(), Number(await tabs.nth(index + 1).locator('small').innerText()))
    if (await entries.count()) assert.equal(await entries.locator('.status.' + status).count(), await entries.count())
  }
  await tabs.first().click()
  const selected = expected.find(i => i.status === 'recommended') ?? expected[0]
  await search.fill('#' + selected.number)
  await p.locator('.entry[data-number="'+selected.number+'"][data-repo="'+nameOf(selected)+'"]').press('Enter')
  assert.equal(await p.locator('.preview .checks > li').count(), 3)
  assert.equal(await p.locator('.preview .primary').getAttribute('href'), selected.url)
  const popup = p.waitForEvent('popup')
  await p.locator('.preview .primary').click()
  const target = await popup
  await target.waitForLoadState()
  assert.equal(clicked, selected.url)
  assert.equal(target.url(), selected.url)
  await target.close()
  console.log('Desktop: ' + expected.length + ' tasks, search, flags, evidence, outbound ' + clicked)
  await p.locator('.preview [data-save-issue]').click()
  await p.locator('[data-nav=repos]').click()
  const card = p.locator('.repo-card[data-repo="'+repo.full_name+'"]')
  await card.waitFor()
  await checkWidth()
  await p.screenshot({path:dir+'/repos.png'})
  assert.equal(await p.locator('.repo-card').count(), repos.length)
  if (repo.contributing_url) assert.equal(await card.locator('.contribution').getAttribute('href'), repo.contributing_url)
  await card.locator('[data-save-repo]').click()
  await card.locator('[data-browse]').click()
  await entries.first().waitFor()
  assert.deepEqual(await entries.evaluateAll(nodes => [...new Set(nodes.map(x=>x.dataset.repo))]),[repo.full_name])
  await p.goBack()
  await card.waitFor()
  await p.locator('[data-nav=saved]').click()
  await p.reload()
  await p.locator('.saved-issue').waitFor()
  await p.locator('.saved-repo').waitFor()
  await p.locator('[data-locale]').click()
  await p.locator('[data-theme-toggle]').click()
  await p.reload()
  await p.locator('html.dark[lang=en] .saved-issue').waitFor()
  await checkWidth()
  await p.screenshot({path:dir+'/saved.png'})
  await p.locator('.saved-issue [data-save-issue]').click()
  await p.locator('.saved-repo [data-save-repo]').click()
  await p.reload()
  await p.getByText('Nothing saved yet').waitFor()
  await p.locator('[data-nav=issues]').click()
  await entries.first().waitFor()
  await checkWidth()
  await p.screenshot({path:dir+'/english.png'})
  await p.locator('[data-theme-toggle]').click()
  await p.locator('[data-locale]').click()
  console.log('Filters, share URL, repositories, back, save/reload/remove, English dark mode: passed')
  const second = expected.find(i => i.id !== selected.id && i.events?.length) || expected.find(i => i.id !== selected.id) || selected
  await p.setViewportSize({ width:390, height:844 })
  await p.goto(url)
  await entries.first().waitFor()
  await checkWidth()
  await p.screenshot({ path:dir + '/mobile.png' })
  await p.locator('[data-filters]').press('Enter')
  await p.locator('dialog.filters-panel[open]').waitFor()
  await checkWidth()
  await p.screenshot({path:dir+'/filters-mobile.png'})
  await p.keyboard.press('Escape')
  await entries.first().click()
  const detail = p.locator('dialog.mobile-detail[open]')
  await detail.waitFor()
  await checkWidth()
  assert.equal(await detail.locator('.checks > li').count(), 3)
  await p.screenshot({ path:dir + '/mobile-detail.png' })
  await p.keyboard.press('Escape')
  assert.equal(await detail.count(), 0)
  await p.goto(url + '?issue=' + encodeURIComponent(keyOf(second)))
  await detail.waitFor()
  assert.equal(await detail.locator('.primary').getAttribute('href'), second.url)
  if (second.events?.length) {
    assert.equal(await detail.locator('.timeline [data-event]').count(), second.events.length)
    await p.screenshot({ path:dir + '/mobile-timeline.png' })
  }
  await p.goto(url+'?practice=1&state=recommended')
  await practice.waitFor()
  assert.equal(await practice.getAttribute('aria-checked'), 'true')
  await expand()
  assert.equal(await entries.count(), coding.length)
  await checkWidth()
  console.log('Mobile: detail, keyboard, deep link #' + second.number)
  const stale = await context.newPage()
  stale.on('pageerror', err => errors.push(err.message))
  await stale.clock.install({ time: new Date(meta.generated_at) })
  await stale.goto(url)
  await stale.locator('.entry').first().waitFor()
  assert.equal(await stale.locator('[data-snapshot-delayed]').count(), 0)
  await stale.clock.fastForward(92*60*1000)
  const warning = stale.locator('[data-snapshot-delayed]')
  await warning.waitFor()
  assert.match(await warning.innerText(), /90 分钟/)
  assert.equal(await warning.locator('a').getAttribute('href'), 'https://github.com/NeverBeforr/first-issue-radar/actions/workflows/refresh.yml')
  await stale.setViewportSize({width:390, height:844})
  assert.equal(await stale.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true)
  await stale.screenshot({path:dir+'/delayed-mobile.png'})
  await stale.setViewportSize({width:1440, height:1080})
  await stale.clock.fastForward((meta.ttl_hours * 3600 + 2 - 92*60) * 1000)
  await stale.locator('.alertbar').waitFor()
  assert.equal(await stale.locator('.entry .recommended').count(), 0)
  assert.equal(await stale.locator('.tabs small').nth(1).innerText(), '0')
  await stale.route('**/data/issues.json', route => route.fulfill({ json: { batch_id:'old',items:[] } }))
  await stale.reload()
  await stale.getByRole('alert').waitFor()
  await stale.unroute('**/data/issues.json')
  await stale.getByText('重新加载').click()
  await stale.locator('.entry').first().waitFor()
  assert.deepEqual(errors, [])
  console.log('Expiry, mixed-batch refusal, reload recovery: passed')
  const partial = expected.find(i => !i.complete && i.checked_at)
  if (partial) {
    const page = await context.newPage()
    await page.goto(url + '?lang=zh&issue=' + encodeURIComponent(keyOf(partial)))
    const part = page.locator('.preview .check-stamps')
    await part.waitFor()
    assert.match(await part.innerText(), /部分核查/)
    assert.equal(await part.locator('[data-check-time]').getAttribute('datetime'), partial.checked_at)
    await page.close()
  }
  await checkRecheck(selected)
  // A newer scheduled batch can arrive while a tab stays open. It must be
  // picked up without a reload, retaining the active language and filters.
  const polling = await context.newPage()
  polling.on('pageerror', err => errors.push(err.message))
  await polling.clock.install({ time: new Date(meta.generated_at) })
  await polling.goto(url + '?practice=1&lang=en')
  const refreshStamp = polling.locator('[data-snapshot-time]')
  await refreshStamp.waitFor()
  await polling.clock.fastForward(92*60000)
  await polling.locator('[data-snapshot-delayed]').waitFor()
  assert.match(await polling.locator('[data-snapshot-delayed]').innerText(), /Snapshot delayed/)
  const newer = new Date(Date.parse(meta.generated_at) + 95*60000).toISOString()
  for (const key of ['metadata','repositories','issues']) {
    const batch = { ...data(key), batch_id:'more-recent' }
    if (key === 'metadata') batch.generated_at = newer
    await polling.route('**/data/' + key + '.json', route => route.fulfill({json:batch}))
  }
  await polling.clock.fastForward(45*60000)
  await polling.locator('[data-snapshot-time][datetime="'+newer+'"]').waitFor()
  assert.equal(await polling.locator('[data-snapshot-delayed]').count(),0)
  assert.equal(await polling.locator('[data-practice]').getAttribute('aria-checked'),'true')
  assert.equal(await polling.locator('html').getAttribute('lang'),'en')
  await polling.close()
  console.log('Open tab picks up a new full batch without losing filters')
  assert.deepEqual(errors, [])
} finally {
  await b.close()
}

async function checkRecheck(selected) {
  const ctx = await localContext()
  const candidate = items.find(i => i.status === 'recommended' && !i.comments_count && !i.events?.length)
  // An older batch can have no unclaimed recommendations. Seed only this context.
  const item = candidate ?? {
    ...selected, status: 'recommended', complete: true, stale_source: false, checked_at: meta.generated_at,
    labels: ['good first issue'], comments_count: 0, events: [],
    checks: ['assignee', 'comments', 'pr'].map(key => ({ key, state: 'clear', detail: '无' }))
  }
  if (!candidate) {
    const batch = rows => ({ batch_id: meta.batch_id, items: rows })
    await ctx.route(url + 'data/issues.json', route => route.fulfill({
      json: batch(items.map(i => i.id === item.id ? item : i))
    }))
    await ctx.route(url + 'data/repositories.json', route => route.fulfill({
      json: batch(repos.map(r => r.id === item.repo_id ? { ...r, refresh_status: 'ok' } : r))
    }))
  }
  const latest = Math.max(...[meta.generated_at, item.updated_at, item.checked_at].map(Date.parse))
  const updated = new Date(latest + 1000).toISOString()
  const now = new Date(latest + 2000)
  await ctx.clock.setFixedTime(now)
  const repoApi = 'https://api.github.com/repos/' + nameOf(item)
  const issueApi = repoApi + '/issues/' + item.number
  const commentUrl = item.url + '#issuecomment-111'
  const responses = new Map([
    [issueApi, {
      number: item.number, node_id: item.id, html_url: item.url, url: issueApi, title: item.title,
      state: 'open', locked: false, assignees: [], comments: 1, updated_at: updated,
      labels: item.labels.map(name => ({ name }))
    }],
    [issueApi + '/timeline?per_page=100', [{
      event: 'commented', id: 111, html_url: commentUrl, created_at: updated, updated_at: updated,
      user: { type: 'User', login: 'sample-contributor' }, author_association: 'NONE',
      body: 'Could you please assign it to me?'
    }]],
    [repoApi + '/pulls?direction=desc&per_page=100&sort=updated&state=open', []]
  ])
  const link = url + '?state=recommended&issue=' + encodeURIComponent(keyOf(item))
  const pending = Promise.withResolvers()
  async function mockGitHub(page, limited = false) {
    const calls = []
    page.on('pageerror', err => errors.push(err.message))
    await page.route('https://api.github.com/**', async route => {
      const request = route.request()
      const target = new URL(request.url())
      target.searchParams.sort()
      const sent = await request.allHeaders()
      assert.equal(request.method(), 'GET')
      assert.ok(!sent.authorization && !sent.cookie, 'GitHub requests must be anonymous')
      calls.push(target.href)
      const headers = { 'access-control-allow-origin': '*' }
      if (limited) return route.fulfill({
        status: 429, headers: { ...headers, 'retry-after': '60', 'access-control-expose-headers': 'retry-after' },
        json: { message: 'API rate limit exceeded' }
      })
      if (!responses.has(target.href)) return route.abort()
      if (target.href === issueApi) await pending.promise
      return route.fulfill({ headers, json: responses.get(target.href) })
    })
    return calls
  }
  const desktop = await ctx.newPage()
  const requests = await mockGitHub(desktop)
  await desktop.goto(link + '&lang=zh')
  const preview = desktop.locator('.preview')
  const row = desktop.locator(`.entry[data-repo="${nameOf(item)}"][data-number="${item.number}"]`)
  const datetime = locator => locator.getAttribute('datetime')
  await preview.locator('.status.recommended').waitFor()
  await row.locator('.status.recommended').waitFor()
  assert.equal(await datetime(desktop.locator('[data-snapshot-time]')), meta.generated_at)
  assert.equal(await datetime(preview.locator('[data-check-time]')), item.checked_at)
  assert.equal(await preview.locator('[data-rechecked-at]').count(), 0)
  assert.deepEqual(requests, [])
  const recheck = preview.locator('[data-recheck]')
  await recheck.click()
  await preview.locator('[data-recheck-state=pending]').waitFor()
  assert.equal(await recheck.isDisabled(), true)
  await recheck.evaluate(button => button.click())
  pending.resolve()
  await preview.locator('[data-recheck-state=success]').waitFor()
  assert.equal(requests[0], issueApi)
  assert.deepEqual(requests.sort(), [...responses.keys()].sort())
  assert.equal(await preview.locator('[data-event=claim] a').getAttribute('href'), commentUrl)
  assert.equal(await datetime(desktop.locator('[data-snapshot-time]')), meta.generated_at)
  for (const scope of [preview, row]) {
    await scope.locator('.status.confirm').waitFor()
    assert.equal(await datetime(scope.locator('[data-check-time]')), item.checked_at)
    assert.equal(Date.parse(await datetime(scope.locator('[data-rechecked-at]'))), now.getTime())
  }
  await row.scrollIntoViewIfNeeded()
  await desktop.screenshot({ path: dir + '/recheck.png' })

  const mobile = await ctx.newPage()
  await mobile.setViewportSize({ width: 390, height: 844 })
  const blocked = await mockGitHub(mobile, true)
  await mobile.goto(link + '&lang=en')
  const dialog = mobile.locator('dialog.mobile-detail[open]')
  const button = dialog.locator('[data-recheck]')
  await button.click()
  const limited = dialog.locator('[data-recheck-state=limited]')
  await limited.waitFor()
  assert.match(await limited.innerText(), /rate limit/i)
  assert.deepEqual(blocked, [issueApi])
  assert.equal(await button.isDisabled(), true)
  assert.equal(await datetime(dialog.locator('[data-check-time]')), item.checked_at)
  assert.equal(await dialog.locator('[data-rechecked-at]').count(), 0)
  assert.equal(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth), true)
  await mobile.screenshot({ path: dir + '/recheck-limited-mobile.png' })
  console.log('Recheck: anonymous claim, snapshot timestamps and mobile 429 passed for ' + keyOf(item))
}
