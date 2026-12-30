<script setup lang="ts">
import { ref } from 'vue'
import { X, ExternalLink } from 'lucide-vue-next'
import { usePulseLocale } from '~/utils/locale'
import { repositoryUrl } from '~/utils/brand'
import type { Metadata } from '~/utils/issues'
defineProps<{ meta?: Metadata }>()
const { t, absolute } = usePulseLocale()
const dialog = ref<HTMLDialogElement>()
defineExpose({ open: () => dialog.value?.showModal() })
</script>
<template>
  <dialog ref="dialog" class="help" aria-labelledby="guide-title">
    <div class="dialog-top"><h2 id="guide-title">{{ t('如何判断任务能否参与？','How we check availability') }}</h2>
      <button :aria-label="t('关闭筛选说明','Close guide')" @click="dialog?.close()"><X :size="20"/></button>
    </div>
    <section>
      <p>{{ t('从 GitHub 公开仓库按新人和求助标签筛选任务。语言为仓库主语言，难度根据标签判断。维护者回应只统计候选任务中可识别的人工评论。','Issues come from public GitHub repositories. Language refers to the repository. Level is based on labels. Maintainer activity is limited to identifiable human replies on sampled issues.') }}</p>
      <p>{{ t('编程实践按任务要做的工作筛选，包含代码、测试和工程配置。同一状态下优先展示编程实践，再穿插不同仓库。相同仓库、状态和工作内容的重复模板会折叠，数量仍按每条 Issue 统计。','Coding tasks involve code, testing or tooling. Within each status, coding tasks come first, interleaved by repository. Repeated templates in the same repository, status and work category are folded. Counts include every matching issue.') }}</p>
      <ul>
        <li><StatusMark status="recommended" />{{ t('有新人依据，最近核查未发现占用。','Beginner-friendly with no claim detected.') }}</li>
        <li><StatusMark status="confirm" />{{ t('有意向、证据不全、核查过期或难度未明。','Claim interest, gaps, stale evidence or unknown difficulty.') }}</li>
        <li><StatusMark status="taken" />{{ t('已有负责人、已确认认领或相关开发中的 PR。','Assigned, confirmed or actively being addressed by a PR.') }}</li>
        <li><StatusMark status="excluded" />{{ t('已关闭、锁定等，默认不展示。','Closed, locked or otherwise unavailable. Hidden by default.') }}</li>
      </ul>
      <p>{{ t('认领、退出和维护者确认按时间核对。一人退出不代表其他人也退出。PR 仅提及任务、只完成一部分，或多项线索提示可能相关时，需要进一步核实。','Claims, withdrawals and maintainer replies are checked in order. One person leaving does not release other claims. A PR mention, partial fix or multiple clues suggesting a match need verification.') }}</p>
      <p>{{ t('除明确关联的 PR 外，每仓最多补查最近更新的 100 条开放 PR（含草稿）。更早的 PR 和非正式认领仍可能漏掉。','Beyond linked PRs, we check up to 100 recently updated open PRs per repository, including drafts. Older PRs and informal claims can be missed.') }}</p>
      <p>{{ t('仅覆盖本次检查能识别的公开信号。核查超过 '+(meta?.ttl_hours ?? 36)+' 小时会撤下推荐。请先回到原文确认，推荐不保证无人参与或一定合入。','Only public signals in this sample are checked. Recommendations expire after '+(meta?.ttl_hours ?? 36)+' hours. Always confirm availability on GitHub.') }}</p>
      <p v-if="meta">{{ t('快照生成时间','Snapshot created') }} {{ absolute(meta.generated_at) }}<br>{{ t('最近成功更新','Last successful refresh') }} {{ absolute(meta.last_success_at) }}</p>
      <p v-if="meta">{{ t('本次发现 '+meta.candidate_count+' 条候选，展示范围 '+meta.issue_count+' 条，已完成核查 '+meta.checked_count+' 条。','Found '+meta.candidate_count+' candidates, sampled '+meta.issue_count+' issues, completed '+meta.checked_count+' checks.') }}
        {{ t('成功 '+meta.successful_repos+' 仓，失败 '+(meta.failed_repos ?? 0)+' 仓，跳过 '+(meta.skipped_repos ?? 0)+' 仓。',meta.successful_repos+' repositories refreshed, '+(meta.failed_repos ?? 0)+' failed, '+(meta.skipped_repos ?? 0)+' skipped.') }}
        <span v-if="meta.partial">{{ t('部分来源或标签未完整覆盖。','Some repositories or labels have limited coverage.') }}</span>
      </p>
      <p><a :href="repositoryUrl + '/issues/new'" rel="noopener noreferrer" target="_blank">{{ t('建议收录新仓库','Suggest a repository') }} <ExternalLink :size="13"/></a> · <a :href="repositoryUrl" target="_blank" rel="noopener noreferrer">{{ t('项目源码','Source code') }}</a></p>
      <p>{{ t('参考','Based on') }} <a href="https://github.com/DeepSourceCorp/good-first-issue" target="_blank" rel="noopener noreferrer">Good First Issue</a> · <a href="/LICENSE.txt" target="_blank" rel="noopener noreferrer">{{ t('MIT 许可','MIT license') }}</a></p>
    </section>
  </dialog>
</template>
