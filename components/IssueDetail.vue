<script setup lang="ts">
import { computed, ref, useId } from 'vue'
import { ArrowUpRight, BookOpen, Check, CircleHelp, Copy, ExternalLink, GitPullRequest, History, MessageSquareText, RefreshCw, UserRound, ShieldCheck, Info } from 'lucide-vue-next'
import { usePulseLocale } from '~/utils/locale'
import { eventLabels, workLabel, type Row } from '~/utils/issues'
import type { Recheck } from '~/utils/recheck'
const props = defineProps<{ item: Row, saved: boolean, now: number, recheck?: Recheck }>()
defineEmits<{ save: [], recheck: [] }>()
const { t, text, absolute, ago } = usePulseLocale()
const noteId = useId()
const pending = computed(() => props.recheck?.state === 'pending')
const retryTime = computed(() => {
  const retryAt = props.recheck?.retryAt
  return retryAt && retryAt > props.now ? new Date(retryAt).toISOString() : undefined
})
const recheckMessage = computed(() => {
  switch (props.recheck?.state) {
    case 'pending': return t('正在向 GitHub 核实这条 Issue…','Checking this issue on GitHub…')
    case 'success': return t('复查完成，仅本页有效。','Rechecked for this page only.')
    case 'limited': return t('GitHub 已限流，请稍后重试或查看原文。','GitHub rate limit reached. Try again later or view the source.')
    case 'incomplete': return t('复查未完成，部分信息仍需到 GitHub 确认。','Recheck incomplete. Verify the missing details on GitHub.')
    case 'error': return t('复查失败，请稍后重试或查看原文。','Recheck failed. Try again later or view the source.')
  }
})
const signal = {
  assignee: { icon: UserRound, label: () => t('负责人','Assignee') },
  comments: { icon: MessageSquareText, label: () => t('认领讨论','Claims') },
  pr: { icon: GitPullRequest, label: () => t('关联 PR','Linked PR') }
}
const next = {
  recommended: () => t('先读贡献指南，再到原文确认最新讨论，按项目约定留言。','Read the guide and check the latest discussion before claiming this issue.'),
  taken: () => t('已有参与信号，建议先与维护者确认是否还需要协作。','Someone is involved. Ask a maintainer whether they need help.'),
  confirm: () => t('请先查看最新讨论，向维护者确认任务是否仍然开放给新人。','Ask the maintainers whether this task is still available.'),
  excluded: () => t('目前不建议投入，试试其他任务。','Please consider another issue.')
}
const copied = ref<'ok' | 'error'>()
function prNumber(url: string) {
  const number = url.match(/\/pull\/(\d+)$/)?.[1]
  return number ? ' · #' + number : ''
}
async function copyLink() {
  try {
    await navigator.clipboard.writeText(props.item.url)
    copied.value = 'ok'
  } catch { copied.value = 'error' }
}
</script>

<template>
  <article class="detail">
    <div class="detail-pad">
      <div class="flex items-center gap-2 flex-wrap">
        <StatusMark :status="item.status" />
        <span class="mono num">#{{ item.number }}</span>
        <a :href="item.url" class="original ml-auto" rel="noopener noreferrer" target="_blank">{{ t('查看原文','Source') }} <ArrowUpRight :size="15"/></a>
        <button type="button" class="copy" :aria-label="t('复制 Issue 链接','Copy GitHub link')" @click="copyLink">
          <Check v-if="copied === 'ok'" :size="16" /><Copy v-else :size="16" />
        </button>
        <SaveButton :saved="saved" @click="$emit('save')"/>
      </div>
      <div aria-live="polite" class="stamp" v-if="copied">{{ copied === 'ok' ? t('原文链接已复制','Source link copied') : t('请手动复制原文链接','Copy the original link manually') }}</div>
      <div class="check-bar">
        <div class="check-stamps">
          <p>
            <span>{{ item.snapshotComplete ? t('全量核查','Snapshot check') : t('部分核查','Partial check') }} <b v-if="item.checked_at">{{ ago(item.checked_at, now, true) }}</b></span>
            <time v-if="item.checked_at" data-check-time :datetime="item.checked_at">{{ absolute(item.checked_at) }}</time>
            <span v-else data-check-time>{{ t('尚未核实','Not verified') }}</span>
          </p>
          <p v-if="recheck?.at">
            <span>{{ t('手动复查','Rechecked') }} <b>{{ ago(recheck.at, now, true) }}</b></span>
            <time data-rechecked-at :datetime="recheck.at">{{ absolute(recheck.at) }}</time>
          </p>
        </div>
        <button type="button" data-recheck :disabled="pending || !!retryTime" :aria-busy="pending"
          :aria-describedby="noteId" :title="t('匿名读取 GitHub 公开数据，仅复查这一条 Issue','Check this issue using GitHub’s public API without signing in')"
          @click="$emit('recheck')">
          <RefreshCw aria-hidden="true" :class="{ 'animate-spin': pending }" :size="15" />
          {{ pending ? t('核查中…','Checking…') : t('重新核查','Recheck') }}
        </button>
      </div>
      <div :id="noteId" :data-recheck-state="recheck?.state" role="status" aria-atomic="true" class="check-note"
        :class="{ warn: recheck && !pending && recheck.state !== 'success' }">
        <template v-if="recheckMessage">
          {{ recheckMessage }}
          <span v-if="retryTime && !pending">{{ t('可重试时间','Retry after') }} <time :datetime="retryTime">{{ absolute(retryTime) }}</time></span>
        </template>
      </div>
      <h2><a :href="item.url" target="_blank" rel="noopener noreferrer">{{ item.title }}</a></h2>
      <a class="repo-link source-line" :href="item.repo.url" target="_blank" rel="noopener noreferrer">{{ item.repo.full_name }} <ExternalLink :size="12"/></a>
      <div class="labels flex flex-wrap gap-2">
        <span v-for="tag in item.labels" :key="tag">{{ tag }}</span>
      </div>
      <p v-if="item.excerpt" class="excerpt">{{ item.excerpt }}</p>
      <p v-else class="excerpt">{{ t('原文没有可展示的摘要，请前往 GitHub 查看完整描述。','No excerpt available. Read the full description on GitHub.') }}</p>
      <div class="meta-grid">
        <div>{{ t('工作内容','Work involved') }}<b>{{ text(workLabel(item.work_type)) }}</b></div>
        <div>{{ t('任务类型','Type') }}<b>{{ text(item.kind) }}</b></div>
        <div>{{ t('难度','Level') }}<b>{{ text(item.difficulty) }}</b></div>
        <div>{{ t('难度依据','Basis') }}<b>{{ text(item.difficulty_reason) }}</b></div>
      </div>
    </div>
    <section class="signals">
      <h3><ShieldCheck :size="19" /> {{ t('参与核查','Availability checks') }}</h3>
      <p class="basis" :class="item.status">{{ text(item.reason) }}</p>
      <p v-if="item.warning && item.warning !== item.reason" class="warn">{{ text(item.warning) }}</p>
      <ul class="checks">
        <li v-for="part in item.checks" :key="part.key">
          <span class="signal-name"><component :is="signal[part.key].icon" :size="16" />{{ signal[part.key].label() }}</span>
          <span class="signal-value" :class="part.state">
            <Check v-if="part.state === 'clear'" :size="15" />
            <Info v-else-if="part.state === 'found'" :size="15" /><CircleHelp v-else :size="15" />
            <a v-if="part.url" :href="part.url" rel="noopener noreferrer" target="_blank">{{ text(part.detail) }} <ExternalLink :size="12" /></a>
            <template v-else>{{ text(part.detail) }}</template>
          </span>
        </li>
      </ul>
      <div class="dates">
        <span>{{ t('创建于','Created') }} {{ absolute(item.created_at) }}</span>
        <span>{{ t('更新于','Updated') }} {{ absolute(item.updated_at) }}</span>
      </div>
    </section>
    <section v-if="item.events?.length" class="timeline">
      <h3><History :size="18" />{{ t('参与记录','Participation history') }}</h3>
      <ol>
        <li v-for="(event, index) in item.events" :key="index" :data-event="event.type">
          <time :datetime="event.at" :title="absolute(event.at)">{{ absolute(event.at) }}</time>
          <a :href="event.url" target="_blank" rel="noopener noreferrer">
            {{ text(eventLabels[event.type]) }}{{ prNumber(event.url) }} <ExternalLink :size="12"/>
          </a>
        </li>
      </ol>
      <p class="stamp">{{ t('最多展示 8 条记录，按评论发布或 PR 更新时间排列。部分实现或长期无进展仍需确认。','Up to 8 recent signals by comment date or PR update time. Confirm partial work or inactivity with maintainers.') }}</p>
    </section>
    <footer class="detail-foot">
      <p>{{ next[item.status]() }}</p>
      <div class="actions">
        <a class="primary" :href="item.url" rel="noopener noreferrer" target="_blank">{{ t('前往 GitHub 查看','View on GitHub') }} <ArrowUpRight :size="18" /></a>
        <a v-if="item.repo.contributing_url" class="secondary contribution" :href="item.repo.contributing_url" rel="noopener noreferrer" target="_blank"><BookOpen :size="16" />{{ t('贡献指南','Guide') }}</a>
        <span v-else class="stamp">{{ t('未找到贡献指南','No guide found') }}</span>
      </div>
    </footer>
  </article>
</template>
