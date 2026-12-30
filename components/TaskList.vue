<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ChevronDown, Layers, MessageSquare, ExternalLink, ShieldCheck } from 'lucide-vue-next'
import { isPractice, mentionedFile, issueGroups, workLabel, type Row } from '~/utils/issues'
import { usePulseLocale } from '~/utils/locale'
const props = defineProps<{
  items: Row[], currentId?: string, now: number, saved: Set<string>
  rechecks?: Record<string, { state: string, at?: string }>
}>()
defineEmits<{ select: [row: Row], save: [row: Row] }>()
const { text, t, ago, absolute } = usePulseLocale()
const grouped = computed(() => issueGroups(props.items))
const expanded = ref(new Set<string>())
const hiddenGroup = computed(() => {
  if (!props.currentId) return
  const { groups, membership } = grouped.value
  const key = membership.get(props.currentId)
  if (key && groups.get(key)?.[0]?.id !== props.currentId) return key
})
// Direct URLs, browser history and the saved view can open a folded issue.
watch(hiddenGroup, key => { if (key) expanded.value.add(key) }, { immediate: true })
const rows = computed(() => {
  const { groups, membership } = grouped.value
  return props.items.flatMap(item => {
    const key = membership.get(item.id)
    const recheckedAt = props.rechecks?.[item.id]?.at
    if (!key) return [{ item, recheckedAt, toggle: '', size: 1 }]
    const members = groups.get(key)!
    const open = expanded.value.has(key)
    // Keep the selected task in view if its group is manually collapsed.
    const leader = !open && key === hiddenGroup.value ? props.currentId : members[0]!.id
    if (!open && item.id !== leader) return []
    return [{ item, recheckedAt, toggle: item.id === leader ? key : '', size: members.length }]
  })
})
const allOpen = computed(() => rows.value.length === props.items.length)
function toggleGroup(key: string) {
  if (!expanded.value.delete(key)) expanded.value.add(key)
}
function toggleAll() {
  expanded.value = allOpen.value ? new Set() : new Set(grouped.value.groups.keys())
}
</script>

<template>
  <div v-if="grouped.groups.size" class="fold-summary">
    <span role="status">{{ t('显示 ' + rows.length + ' / ' + items.length + ' 条，计数含折叠项', 'Showing ' + rows.length + ' of ' + items.length + ' including folded issues') }}</span>
    <button data-expand-all :aria-expanded="allOpen" @click="toggleAll">{{ allOpen ? t('折叠同类','Fold similar') : t('全部展开','Expand all') }}</button>
  </div>
  <ul class="items">
    <li v-for="{item, recheckedAt, toggle, size} in rows" :key="item.id" :class="{ chosen: currentId === item.id }">
      <div class="entry-top">
        <a class="task-source" target="_blank" rel="noopener noreferrer" :href="item.repo.url">{{ item.repo.full_name }}</a>
        <a class="num mono" target="_blank" rel="noopener noreferrer" :href="item.url">#{{ item.number }} <ExternalLink :size="12"/></a>
        <SaveButton :saved="saved.has(item.id)" class="ml-auto" @click="$emit('save',item)" />
      </div>
      <button class="entry" :aria-current="currentId === item.id" :data-number="item.number" :data-repo="item.repo.full_name" :data-work="item.work_type ?? 'unknown'"
        @click="$emit('select',item)">
        <strong>{{ item.title }}</strong>
        <span class="entry-bottom">
          <StatusMark :status="item.status"/>
          <span class="work" :class="{ technical: isPractice(item.work_type) }">{{ text(workLabel(item.work_type)) }}</span>
          <span class="lang" :title="t('仓库主语言','Repository language')"><i></i>{{ text(item.repo.language) }}</span>
          <span v-if="item.kind !== '其他' && !workLabel(item.work_type).startsWith(item.kind)">{{ text(item.kind) }}</span>
          <span>{{ text(item.difficulty) }}</span>
          <span class="ml-auto flex items-center gap-1"><MessageSquare :size="14"/>{{ item.comments_count }}</span>
        </span>
        <span class="brief-reason">
          <span v-if="item.status === 'recommended' && mentionedFile(item)" class="file-hint">
            {{ t('原文提到','Mentioned') }} <code>{{ mentionedFile(item) }}</code>
          </span>
          <span v-else-if="item.status === 'recommended' && item.has_repro">{{ t('原文包含复现或测试线索','Reproduction or test details in the issue') }}</span>
          <span v-else>{{ text(item.reason) }}</span>
          <span class="entry-times">
            <time :datetime="item.updated_at" :title="absolute(item.updated_at)">{{ t('更新 ','Updated ') }}{{ ago(item.updated_at,now) }}</time>
            <time v-if="item.checked_at" data-check-time :datetime="item.checked_at" :title="absolute(item.checked_at)">
              <ShieldCheck aria-hidden="true" :size="13" />
              {{ item.snapshotComplete ? t('核查 ','Checked ') : t('部分核查 ','Partial check ') }}{{ ago(item.checked_at,now) }}
            </time>
            <span v-else data-check-time>{{ t('尚未核实','Not verified') }}</span>
            <time v-if="recheckedAt" data-rechecked-at :datetime="recheckedAt" :title="absolute(recheckedAt)">{{ t('复查 ','Rechecked ') }}{{ ago(recheckedAt,now) }}</time>
          </span>
        </span>
      </button>
      <button v-if="toggle" data-group-toggle :aria-expanded="expanded.has(toggle)" @click="toggleGroup(toggle)">
        <Layers :size="14" />
        {{ expanded.has(toggle) ? t('折叠同模板任务','Fold similar issues') : t('展开另 ' + (size-1) + ' 条同模板任务','Show ' + (size-1) + ' more from this template') }}
        <ChevronDown :size="14" />
      </button>
    </li>
  </ul>
</template>
