<script setup lang="ts">
import { computed, ref, shallowRef, onMounted, onUnmounted, watch, nextTick } from 'vue'
import {
  ArrowDownWideNarrow, ArrowUpRight, BookOpen, Bookmark, ChevronDown, CircleDot, Clock3, CodeXml, Compass,
  FolderGit2, Github, Info, Link2, Moon, RefreshCw, Search, SearchX, SlidersHorizontal, Sun, X
} from 'lucide-vue-next'
import {
  applyFilters, snapshotDelayed, defaults, dimensions, filterIssues, isPractice, issueName, labels, loadSnapshot, parseRoute, readSaved, workLabel,
  shareable, sortIssues, states, visibleIssue, type Row, type Route, type Saved, type Repository
} from './utils/issues'
import { carryChecks, recheckViewer, type Recheck } from './utils/recheck'
import { isViewer, recheckPublished } from './utils/issues'
import { usePulseLocale } from './utils/locale'
import { productName, repositoryUrl, titles } from './utils/brand'

const { locale, t, text, ago, absolute } = usePulseLocale()
const route = ref({ ...defaults })
const snapshot = shallowRef<Awaited<ReturnType<typeof loadSnapshot>>>()
const loaded = ref(false)
const rechecks = shallowRef<Record<string, Recheck>>({})
const pending = new Map<string, AbortController>()
const excludedPreview = ref('')
let blockedUntil = 0
const dark = ref(false)
const library = ref<Saved[]>([])
const savedIds = computed(() => new Set(library.value.map(s => s.id)))
const blockedStorage = ref(false)
const now = ref(Date.now())
const guide = ref<{ open: () => void }>()
const filterPanel = ref<{ open: () => void }>()
const mobileDetail = ref<HTMLDialogElement>()
const preview = ref<HTMLElement>()
const search = ref<HTMLInputElement>()
const compact = ref(false)
const shareMessage = ref('')
const repoQuery = ref('')
const nav = computed(() => [
  { key: 'issues', icon: Compass, name: t('探索任务','Issues') },
  { key: 'repos', icon: FolderGit2, name: t('开源仓库','Repositories') },
  { key: 'saved', icon: Bookmark, name: t('我的收藏','Saved') }
])
const heading = computed(() => ({
  issues: t('探索开源任务','Explore open issues'),
  repos: t('发现开源仓库','Explore repositories'),
  saved: t('我的收藏','Saved items')
}[route.value.view]))
const repos = computed(() => snapshot.value?.repos ?? [])
const entries = computed<Row[]>(() => {
  const data = snapshot.value
  if (!data) return []
  return data.issues.map(item => {
    const repo = data.repoMap.get(item.repo_id)!
    return { ...visibleIssue(rechecks.value[item.id]?.item ?? item, now.value, data.meta.ttl_hours, repo), repo, snapshotComplete:item.complete }
  })
})
const stats = computed(() => {
  const counts = new Map(repos.value.map(r => [r.id, { count: 0, recommended: 0, practice: 0 }]))
  for (const row of entries.value) {
    if (row.status === 'excluded') continue
    const info = counts.get(row.repo_id)!
    info.count++
    if (row.status === 'recommended') {
      info.recommended++
      if (isPractice(row.work_type)) info.practice++
    }
  }
  return counts
})
const browseRepos = computed(() => repos.value.filter(r =>
  [r.full_name, r.language, r.description, text(r.area)].join(' ').toLowerCase().includes(repoQuery.value.toLowerCase().trim()))
  .sort((a,b) => stats.value.get(b.id)!.practice - stats.value.get(a.id)!.practice ||
    stats.value.get(b.id)!.recommended - stats.value.get(a.id)!.recommended ||
    stats.value.get(b.id)!.count - stats.value.get(a.id)!.count || a.full_name.localeCompare(b.full_name)))
const filtered = computed(() => filterIssues(entries.value, route.value, now.value))
const practiceCount = computed(() => {
  const practice = applyFilters(route.value, { practice: '1' })
  return filterIssues(entries.value, practice, now.value).filter(i => i.status === 'recommended').length
})
const shown = computed(() => sortIssues(filtered.value.filter(i => route.value.state === 'all' || i.status === route.value.state), route.value.order))
const count = (state: typeof states[number]) => state === 'all' ? filtered.value.length : filtered.value.filter(i => i.status === state).length
const selected = computed(() => {
  const id = route.value.issue
  if (!id) return undefined
  if (id === excludedPreview.value) return entries.value.find(i => i.status === 'excluded' && issueName(i.repo, i) === id)
  const matches = shown.value.filter(i => issueName(i.repo, i) === id || String(i.number) === id)
  return matches.length === 1 ? matches[0] : undefined
})
const current = computed(() => route.value.issue ? selected.value : shown.value[0])
const delayed = computed(() => snapshot.value && snapshotDelayed(snapshot.value.meta.generated_at, now.value))
const outdated = computed(() => entries.value.filter(i => i.stale).length)
const hasRecommendation = computed(() => entries.value.some(i => i.status === 'recommended'))
const chips = computed(() => {
  const values = route.value
  return ([...dimensions, 'repo'] as const).flatMap(key => {
    const value = values[key]
    if (!value) return []
    let title = text(value)
    if (key === 'repo' || key === 'language') title = value
    if (key === 'work') title = text(workLabel(value))
    if (key === 'age') title = value === '1' ? t('近 24 小时','Last 24 hours') : t('近 '+value+' 天','Last '+value+' days')
    return [{ key, title }]
  })
})
const favourites = computed(() => library.value.map(s => ({
  ...s, issue: entries.value.find(i => i.id === s.id),
  repo: repos.value.find(r => r.id === s.id)
})))
const savedRepos = computed(() => favourites.value.filter(f => f.type === 'repo'))
const savedTasks = computed(() => favourites.value.filter(f => f.type === 'issue'))

function persist(key: string, data: string) {
  try { localStorage.setItem('pulse.' + key, data) }
  catch { blockedStorage.value = true }
}
function toggle(item: Saved) {
  library.value = savedIds.value.has(item.id) ? library.value.filter(s => s.id !== item.id) : [item, ...library.value]
  persist('saved', JSON.stringify(library.value))
}
function saveIssue(item: Row) {
  toggle({ id: item.id, type: 'issue', title: issueName(item.repo, item) + ' · ' + item.title, url:item.url })
}
function saveRepo(repo: Repository) {
  toggle({ id: repo.id, type: 'repo', title: repo.full_name, url: repo.url })
}
function navigate(patch: Partial<Route>, replace = false) {
  const next = { ...route.value, ...patch }
  const value = shareable(next)
  if (value === shareable(route.value)) return
  shareMessage.value = ''
  const target = location.pathname + value
  if (replace) history.replaceState(history.state, '', target)
  else history.pushState({ ...history.state, pulse: true }, '', target)
  route.value = next
}
// Manual checks stay in memory. Do not navigate back to an issue the user left.
async function recheck(item: Row) {
  const key = item.id
  const prior = rechecks.value[key]
  const start = Date.now()
  if (pending.has(key) || (prior?.retryAt ?? 0) > start) return
  function record(result: Recheck) {
    rechecks.value = { ...rechecks.value, [key]: result }
  }
  if (blockedUntil > start) {
    record({ ...prior, state:'limited', retryAt:blockedUntil })
    return
  }
  const controller = new AbortController()
  pending.set(key, controller)
  const timerId = setTimeout(() => controller.abort(), 20000)
  record({ ...prior, state:'pending', retryAt:undefined })
  try {
    const original = snapshot.value!.issues.find(i => i.id === key)!
    const result = isViewer()
      ? await recheckViewer(item, original, controller.signal)
      : await recheckPublished(item, snapshot.value!.meta.batch_id, controller.signal)
    if (pending.get(key) !== controller) return
    if (result.state === 'limited') blockedUntil = result.retryAt ?? 0
    const active = current.value?.id === key && route.value.view === 'issues'
    record({ ...result, item:result.item ?? prior?.item, at:result.at ?? prior?.at })
    now.value = Date.now()
    const status = result.item && visibleIssue(result.item, now.value, snapshot.value!.meta.ttl_hours, item.repo).status
    if (result.batchChanged) nextPoll = 0
    if (active && status) {
      const issue = issueName(item.repo, item)
      excludedPreview.value = status === 'excluded' ? issue : ''
      // Keep the checked issue visible when it moves out of the current tab.
      const state = route.value.state === 'all' || status === 'excluded' ? route.value.state : status
      navigate({ issue, state }, true)
    }
  } finally {
    clearTimeout(timerId)
    if (pending.get(key) === controller) pending.delete(key)
  }
}
function changeFilters(patch: Partial<Route>, replace = false) {
  navigate({ ...applyFilters(route.value, patch), issue:'' }, replace)
}
function switchView(view: string) {
  if (view === 'repos') repoQuery.value = ''
  navigate({ ...defaults, view })
  window.scrollTo(0,0)
}
function browse(repo: Repository) {
  navigate({ ...defaults, repo: repo.full_name })
  window.scrollTo(0,0)
}
function openIssue(item: Row) {
  if (route.value.view !== 'issues') {
    navigate({ ...defaults, issue:issueName(item.repo, item) })
    window.scrollTo(0,0)
  } else navigate({ issue:issueName(item.repo, item) })
}
function syncDialog() {
  const modal = mobileDetail.value
  if (compact.value && selected.value && route.value.view === 'issues' && modal) {
    if (!modal.open) modal.showModal()
    modal.scrollTo(0, 0)
  } else if (modal?.open) modal.close()
}
watch(() => [compact.value, selected.value?.id, route.value.view] as const, (next, old) => {
  if (old && next.every((n,i) => old[i] === n)) return
  preview.value?.scrollTo(0,0)
  syncDialog()
}, { flush:'post' })
function closeIssue() {
  if (route.value.issue) navigate({ issue:'' }, true)
}
function pop() {
  route.value = parseRoute(location.search)
  shareMessage.value = ''
}
async function share() {
  try {
    await navigator.clipboard.writeText(location.href)
    shareMessage.value = t('分享链接已复制','Link copied')
  } catch { shareMessage.value = t('请复制浏览器地址栏的链接','Copy the URL from your address bar') }
}
function key(e: KeyboardEvent) {
  if (e.key === '/' && document.activeElement !== search.value && !document.querySelector('dialog[open]')) {
    e.preventDefault()
    search.value?.focus()
  }
}
async function refresh() {
  loaded.value = false
  try {
    snapshot.value = await loadSnapshot()
    nextPoll = Date.now() + 5*60000
  }
  catch { snapshot.value = undefined }
  finally {
    now.value = Date.now()
    loaded.value = true
    await nextTick()
    syncDialog()
  }
}
// When the scheduled run has had time to finish, pick up newer published
// batches in visible tabs. No per-issue GitHub calls happen automatically.
let nextPoll = 0
let polling = false
async function syncPublished(stamp: number) {
  const old = snapshot.value
  const hour = 3600000
  const scheduled = Math.floor((stamp - 20*60000) / hour) * hour + 15*60000
  if (!old || document.hidden || polling || pending.size || stamp < nextPoll ||
      (nextPoll > 0 && Date.parse(old.meta.generated_at) >= scheduled)) return
  polling = true
  nextPoll = stamp + 15*60000
  try {
    const fresh = await loadSnapshot()
    if (pending.size || snapshot.value !== old || fresh.meta.batch_id === old.meta.batch_id ||
        Date.parse(fresh.meta.generated_at) <= Date.parse(old.meta.generated_at)) return
    // Never replace fresh metadata with a previous batch's whole row. Keep
    // only a newer negative check if an in-flight full run missed it.
    rechecks.value = carryChecks(fresh.issues, rechecks.value)
    snapshot.value = fresh
    now.value = Date.now()
  } catch { /* Keep the last verified batch and its original expiry. */ }
  finally { polling = false }
}
// Re-render only when a timestamp, a cooldown or a recommendation expires.
const nextExpiry = computed(() => {
  const data = snapshot.value
  if (!data) return Infinity
  return data.issues.reduce((next,i) => {
    const expires = Date.parse(i.checked_at || '') + data.meta.ttl_hours * 3600000
    return expires >= now.value ? Math.min(expires, next) : next
  }, Infinity)
})
function tick() {
  const stamp = Date.now()
  const retryDue = Object.values(rechecks.value).some(r => r.retryAt && now.value < r.retryAt && r.retryAt <= stamp)
  if (retryDue || stamp > nextExpiry.value || Math.abs(stamp - now.value) >= 60000) now.value = stamp
  if (loaded.value && stamp >= nextPoll) void syncPublished(stamp)
}
function resize() { compact.value = window.innerWidth <= 860 }
function preferences() {
  const requested = new URL(location.href).searchParams.get('lang')
  try {
    dark.value = localStorage.getItem('pulse.theme') === 'dark'
    locale.value = localStorage.getItem('pulse.locale') === 'en' ? 'en' : 'zh'
    library.value = readSaved(localStorage.getItem('pulse.saved'))
  } catch { blockedStorage.value = true }
  if (requested === 'en' || requested === 'zh') {
    locale.value = requested
    // Consume the README entry language once so a manual switch survives reload.
    const link = new URL(location.href)
    link.searchParams.delete('lang')
    history.replaceState(history.state, '', link)
    persist('locale', requested)
  }
}
watch(dark, value => {
  document.documentElement.classList.toggle('dark',value)
  persist('theme',value ? 'dark':'light')
})
useHead(() => ({
  title: titles[locale.value],
  htmlAttrs: { lang: locale.value === 'en' ? 'en' : 'zh-CN' }
}))
watch(locale, value => persist('locale',value))
let timer: ReturnType<typeof setInterval>
onMounted(async () => {
  preferences()
  pop()
  resize()
  window.addEventListener('keydown',key)
  window.addEventListener('resize',resize)
  window.addEventListener('popstate',pop)
  document.addEventListener('visibilitychange',tick)
  timer = setInterval(tick,1000)
  await refresh()
})
onUnmounted(() => {
  clearInterval(timer)
  for (const controller of pending.values()) controller.abort()
  pending.clear()
  window.removeEventListener('keydown',key)
  window.removeEventListener('resize',resize)
  window.removeEventListener('popstate',pop)
  document.removeEventListener('visibilitychange',tick)
})
</script>

<template>
  <header class="top">
    <div class="wrap top-inner">
      <a href="/" class="brand"><img alt="" src="/pulse.svg" width="34" height="34">{{ productName }}</a>
      <nav :aria-label="t('主导航','Main navigation')">
        <button v-for="link in nav" :key="link.key" :data-nav="link.key"
          :aria-current="route.view === link.key ? 'page' : undefined" @click="switchView(link.key)">
          <component :is="link.icon" :size="17" />{{ link.name }}
          <span v-if="link.key === 'saved' && library.length">{{ library.length }}</span>
        </button>
      </nav>
      <div class="tools">
        <button class="guide" @click="guide?.open()"><BookOpen :size="17"/>{{ t('筛选说明','Guide') }}</button>
        <span class="rule-v"></span>
        <button data-locale :title="t('Switch to English','切换中文')" @click="locale = locale === 'en' ? 'zh' : 'en'">{{ t('EN','中文') }}</button>
        <button data-theme-toggle :aria-label="dark ? t('切换浅色','Light mode') : t('切换深色','Dark mode')" @click="dark = !dark">
          <Sun v-if="dark" :size="18"/><Moon v-else :size="18"/>
        </button>
        <a :href="repositoryUrl" target="_blank" rel="noopener noreferrer" :aria-label="productName + ' on GitHub'"><Github :size="19"/></a>
      </div>
    </div>
  </header>
  <main class="wrap">
    <section class="intro">
      <SignalArt/>
      <h1>{{ heading }}<span>.</span></h1>
      <p v-if="route.view === 'issues'">{{ t('找一个适合练手的任务，先核对认领讨论和相关 PR。','Find a task to practice on. Check claims and pull requests before starting.') }}</p>
      <p v-else-if="route.view === 'repos'">{{ t('比较贡献指南、维护者回应和适合新人的任务。','Compare contribution guides, maintainer replies and open issues.') }}</p>
      <p v-else>{{ t('收藏只保存在当前浏览器，不会上传。','Saved items stay in this browser.') }}</p>
    </section>
    <div v-if="blockedStorage" class="alertbar" role="status">{{ t('浏览器存储不可用，偏好与收藏只能在本次浏览中保留。','Storage is unavailable. Changes only last for this session.') }}</div>
    <div v-if="!loaded" class="notice" role="status"><RefreshCw class="animate-spin" :size="25" />{{ t('正在读取任务快照…','Loading issues…') }}</div>
    <div v-else-if="!snapshot" class="notice" role="alert">
      <Info :size="28" /><h2>{{ t('无法读取完整的任务快照','Unable to load the complete snapshot') }}</h2>
      {{ t('请检查网络，或在数据更新后重试。','Check your connection or try again after the next refresh.') }}
      <button class="secondary" @click="refresh"><RefreshCw :size="16"/>{{ t('重新加载','Reload') }}</button>
    </div>
    <template v-else>
      <div v-if="delayed || outdated || !hasRecommendation || snapshot.meta.failed_repos" class="alertbar" role="status">
        <Info :size="16"/>
        <span>
          <span v-if="delayed" data-snapshot-delayed>
            <strong>{{ t('全量刷新延迟','Snapshot delayed') }}</strong> ·
            {{ t('已超过 90 分钟未更新。开始前请在任务详情中重新核查。','No update for over 90 minutes. Recheck the issue before starting.') }}
            <a :href="repositoryUrl + '/actions/workflows/refresh.yml'" target="_blank" rel="noopener noreferrer" class="underline">{{ t('刷新记录','Refresh history') }} ↗</a>
          </span>
          <template v-if="snapshot.meta.failed_repos">{{ t(snapshot.meta.failed_repos + ' 个仓库未能更新。','Refresh failed for ' + snapshot.meta.failed_repos + (snapshot.meta.failed_repos === 1 ? ' repository. ' : ' repositories. ')) }}</template>
          <template v-if="outdated">{{ t(outdated + ' 条任务缺少有效核查，已排除在推荐之外。','We excluded ' + outdated + (outdated === 1 ? ' issue' : ' issues') + ' without fresh checks from recommendations.') }}</template>
          <template v-else-if="!hasRecommendation">{{ t('暂时没有推荐任务。可以先查看待确认项和最新讨论。','No recommendations yet. Check tentative tasks and recent replies.') }}</template>
        </span>
      </div>
      <template v-if="route.view === 'issues'">
        <section class="toolbar" :aria-label="t('搜索和筛选','Search and filter')">
          <label class="search"><Search :size="19" />
            <input ref="search" :value="route.q" :aria-label="t('搜索任务','Search issues')" maxlength="500"
              @input="changeFilters({ q:($event.target as HTMLInputElement).value }, true)"
              :placeholder="t('搜索仓库、任务标题、编号或标签','Search repo, issue, number or label')" type="search" />
            <kbd v-if="!route.q" aria-hidden="true">/</kbd>
          </label>
          <button data-filters class="secondary" @click="filterPanel?.open()"><SlidersHorizontal :size="16"/>{{ t('筛选','Filters') }}<small v-if="chips.length">{{ chips.length }}</small></button>
          <label class="select"><ArrowDownWideNarrow :size="17"/>
            <select name="order" :value="route.order" :aria-label="t('排序方式','Sort issues')" @change="navigate({order:($event.target as HTMLSelectElement).value})">
              <option value="recommended">{{ t('推荐排序','Recommended') }}</option>
              <option value="created">{{ t('最新发布','Newest') }}</option>
              <option value="updated">{{ t('最近更新','Recently updated') }}</option>
            </select><ChevronDown :size="15"/>
          </label>
          <button class="secondary share" data-share @click="share"><Link2 :size="16"/>{{ t('分享','Share') }}</button>
          <span class="updated snapshot-time"><Clock3 :size="16" aria-hidden="true"/><span>
            <time data-snapshot-time :datetime="snapshot.meta.generated_at">{{ t('全量刷新于 ','Snapshot · ') }}{{ absolute(snapshot.meta.generated_at) }}</time>
            <small>{{ t('每小时第 15 分钟启动采集','Scan scheduled at 15 past each hour') }}</small>
          </span></span>
        </section>
        <p v-if="shareMessage" class="share-note" role="status">{{ shareMessage }}</p>
        <div class="practice-bar">
          <button data-practice role="switch" :aria-checked="route.practice === '1'" aria-describedby="practice-scope"
            @click="changeFilters({ practice:route.practice ? '' : '1' })">
            <CodeXml :size="18" />{{ t('仅看编程实践','Coding tasks only') }}<span class="switch-track" aria-hidden="true"></span>
          </button>
          <span id="practice-scope">{{ t('代码开发、测试验证与工程配置','Code, tests and tooling') }}</span>
          <span class="practice-count" role="status">{{ t('其中推荐 ' + practiceCount + ' 条', practiceCount + ' recommended') }}</span>
        </div>
        <div v-if="chips.length || route.q || route.state !== 'all'" class="chips">
          <span>{{ shown.length }} {{ t('条匹配','matches') }}</span>
          <button v-for="c in chips" :key="c.key" @click="changeFilters({ [c.key]:'' })">{{ c.title }}<X :size="13"/></button>
          <button class="clear" @click="changeFilters(defaults)">{{ t('清空筛选','Clear filters') }}</button>
        </div>
        <div v-if="route.issue && !selected" role="status" class="alertbar">
          {{ t('此任务不在当前结果中。请更新筛选或回到完整列表。','This issue is not in these results. Try resetting your filters.') }}
          <button @click="changeFilters(defaults)">{{ t('查看全部','Show all') }}</button>
        </div>
        <div class="workspace">
          <section class="board" :aria-label="t('任务列表','Issues')">
            <div class="tabs">
              <button v-for="f in states" :key="f" :data-state="f" :aria-pressed="route.state === f" @click="changeFilters({state:f})">
                {{ f === 'all' ? t('全部','All') : text(labels[f]) }}<small>{{ count(f) }}</small>
              </button>
            </div>
            <div v-if="!shown.length" class="notice">
              <SearchX :size="26" />
              <h2 v-if="route.practice && route.state === 'recommended'">{{ t('当前筛选下暂无推荐的编程任务','No recommended coding tasks match these filters') }}</h2>
              <h2 v-else>{{ t('没有匹配的任务','No matching issues') }}</h2>
              <button v-if="route.state !== 'confirm' && count('confirm')" class="primary" @click="changeFilters({state:'confirm'})">
                {{ t('查看需确认的任务','See tasks to verify') }} · {{ count('confirm') }}
              </button>
              <button class="secondary" @click="changeFilters(defaults)">{{ t('重置条件','Reset search') }}</button>
            </div>
            <TaskList v-else :rechecks="rechecks" :items="shown" :current-id="current?.id" :now="now" :saved="savedIds" @select="openIssue" @save="saveIssue"/>
          </section>
          <aside ref="preview" class="preview" :aria-label="t('任务详情','Issue details')">
            <IssueDetail v-if="current" :key="current.id" :item="current" :now="now" :recheck="rechecks[current.id]" @recheck="recheck(current)" :saved="savedIds.has(current.id)" @save="saveIssue(current)" />
            <div v-else class="notice"><CircleDot :size="25"/>{{ t('请从列表选择任务查看详情','Select a task to see details') }}</div>
          </aside>
        </div>
        <dialog ref="mobileDetail" class="mobile-detail" :aria-label="t('任务详情','Issue details')" @cancel.prevent="closeIssue">
          <div class="dialog-top">{{ t('任务详情','Issue details') }}<button :aria-label="t('关闭任务详情','Close issue details')" @click="closeIssue"><X :size="20"/></button></div>
          <IssueDetail v-if="compact && selected" :key="selected.id" :item="selected" :now="now" :recheck="rechecks[selected.id]" @recheck="recheck(selected)" :saved="savedIds.has(selected.id)" @save="saveIssue(selected)" />
        </dialog>
        <FilterPanel ref="filterPanel" :route="route" :repos="repos" @apply="changeFilters" />
      </template>
      <template v-else-if="route.view === 'repos'">
        <div class="toolbar">
          <label class="search"><Search :size="19"/>
            <input type="search" v-model="repoQuery" ref="search" :aria-label="t('搜索仓库','Search repositories')" :placeholder="t('搜索仓库、主语言、技术方向','Search repository, language or category')" />
          </label>
          <span class="stamp">{{ browseRepos.length }} {{ t('个仓库','repositories') }}</span>
        </div>
        <div v-if="!browseRepos.length" class="notice">
          <SearchX :size="26" /><h2>{{ t('没有匹配的仓库','No matching repositories') }}</h2>
          <button class="secondary" @click="repoQuery = ''">{{ t('清空筛选','Clear filters') }}</button>
        </div>
        <div v-else class="repo-grid">
          <RepoBox v-for="r in browseRepos" :key="r.id" :repo="r" :now="now" :saved="savedIds.has(r.id)"
            v-bind="stats.get(r.id)!" @save="saveRepo(r)" @browse="browse(r)"/>
        </div>
      </template>
      <template v-else>
        <div v-if="!library.length" class="notice"><Bookmark :size="26"/><h2>{{ t('还没有收藏','Nothing saved yet') }}</h2>
          <button class="secondary" @click="switchView('issues')">{{ t('探索任务','Explore issues') }}</button>
        </div>
        <template v-else>
          <h2 v-if="savedTasks.length" class="group-title">{{ t('收藏的任务','Saved issues') }} · {{ savedTasks.length }}</h2>
          <ul class="saved-list">
            <li v-for="f in savedTasks" :key="f.id" class="saved-issue">
              <div v-if="f.issue">
                <a :href="f.issue.url" rel="noopener noreferrer" target="_blank">{{ f.issue.repo.full_name }} #{{ f.issue.number }} <ArrowUpRight :size="14"/></a>
                <button v-if="f.issue.status !== 'excluded'" class="saved-title" @click="openIssue(f.issue)">{{ f.issue.title }}</button>
                <p v-else>{{ f.issue.title }}</p>
                <StatusMark :status="f.issue.status" />
              </div>
              <div v-else><a :href="f.url" target="_blank" rel="noopener noreferrer">{{ f.title }} <ArrowUpRight :size="14"/></a>
                <p>{{ t('当前快照未收录','Not in the current snapshot') }}</p>
              </div>
              <SaveButton saved @click="toggle(f)"/>
            </li>
          </ul>
          <h2 v-if="savedRepos.length" class="group-title">{{ t('收藏的仓库','Saved repositories') }} · {{ savedRepos.length }}</h2>
          <div class="repo-grid">
            <div v-for="f in savedRepos" :key="f.id" class="saved-repo">
              <RepoBox v-if="f.repo" :repo="f.repo" :now="now" saved v-bind="stats.get(f.id)!" @save="toggle(f)" @browse="browse(f.repo)" />
              <div v-else class="repo-card">
                <div class="flex justify-between gap-3">
                  <a :href="f.url" target="_blank" rel="noopener noreferrer">{{ f.title }} <ArrowUpRight :size="14"/></a>
                  <SaveButton repo saved @click="toggle(f)"/>
                </div>
                <p>{{ t('当前快照未收录','Not in the current snapshot') }}</p>
              </div>
            </div>
          </div>
        </template>
      </template>
      <footer class="page-foot">
        <span>{{ t('本次收录 ','Snapshot · ') }} {{ repos.length }} {{ t('个仓库','repositories') }} · {{ entries.length }} {{ t('条任务','issues') }}{{ snapshot.meta.partial ? t(' · 部分采样',' · Sampled') : '' }}</span>
        <button @click="guide?.open()">{{ t('数据来源与筛选规则','Sources and filters') }}</button>
      </footer>
    </template>
  </main>
  <GuideDialog ref="guide" :meta="snapshot?.meta"/>
</template>
