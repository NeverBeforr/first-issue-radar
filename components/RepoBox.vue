<!-- Adapted from DeepSourceCorp/good-first-issue, components/RepoBox.vue (MIT). -->
<script setup lang="ts">
import { ArrowRight, BookOpen, Github, Star, ExternalLink } from 'lucide-vue-next'
import { usePulseLocale } from '~/utils/locale'
import type { Repository } from '~/utils/issues'
defineProps<{ repo: Repository, now: number, saved: boolean, count: number, recommended: number, practice: number }>()
defineEmits<{ save: [], browse: [] }>()
const { t, text, ago, absolute } = usePulseLocale()
</script>

<template>
  <article class="repo-card" :data-repo="repo.full_name">
    <div class="flex items-center gap-3">
      <a :href="repo.url" target="_blank" rel="noopener noreferrer" class="repo-name">
        <Github :size="19"/> {{ repo.full_name }} <ExternalLink :size="13" />
      </a>
      <SaveButton class="ml-auto" repo :saved="saved" @click="$emit('save')" />
    </div>
    <p class="repo-desc">{{ repo.description || t('仓库未提供简介','No description available') }}</p>
    <div class="repo-info">
      <span class="lang"><i></i>{{ text(repo.language) }}</span><span>{{ text(repo.area) }}</span>
      <span><Star :size="14"/> {{ repo.stars.toLocaleString() }}</span>
    </div>
    <dl class="repo-stats">
      <div><dt>{{ t('最近推送','Last push') }}</dt><dd :title="absolute(repo.pushed_at)">{{ ago(repo.pushed_at, now) }}</dd></div>
      <div><dt>{{ t('维护者最近回应','Maintainer reply') }}</dt>
        <dd><a v-if="repo.maintenance_url && repo.last_maintained_at" :href="repo.maintenance_url"
          :title="absolute(repo.last_maintained_at)" rel="noopener noreferrer" target="_blank">
          {{ ago(repo.last_maintained_at, now) }} <ExternalLink :size="12" /></a>
          <template v-else>{{ t('暂无记录','Unknown') }}</template></dd>
      </div>
      <div><dt>{{ t('推荐 / 候选','Ready / total') }}</dt><dd>{{ recommended }} / {{ count }}</dd>
        <span v-if="practice" class="practice-stat">{{ t('含编程 ' + practice + ' 条', practice + ' coding') }}</span>
      </div>
    </dl>
    <p v-if="repo.refresh_status === 'stale'" class="warn">{{ t('本次刷新失败，展示上次结果。','Refresh failed. Showing previous results.') }}</p>
    <div class="repo-actions">
      <a v-if="repo.contributing_url" class="contribution" :href="repo.contributing_url" target="_blank" rel="noopener noreferrer">
        <BookOpen :size="16"/> {{ t('贡献指南','Guide') }}
      </a>
      <span v-else class="stamp">{{ t('未找到贡献指南','No guide found') }}</span>
      <button data-browse class="secondary" @click="$emit('browse')">{{ t('查看任务','See issues') }}<ArrowRight :size="15" /></button>
    </div>
  </article>
</template>
