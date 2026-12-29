<script setup lang="ts">
import { Bookmark } from 'lucide-vue-next'
import { usePulseLocale } from '~/utils/locale'
defineProps<{ saved: boolean, repo?: boolean }>()
const { t } = usePulseLocale()
</script>

<template>
  <button type="button" class="save-btn" :aria-pressed="saved"
    :data-save-issue="repo ? undefined : ''" :data-save-repo="repo ? '' : undefined"
    :aria-label="repo ? t('收藏仓库','Save repository') : t('收藏任务','Save issue')"
    :title="saved ? t('取消收藏','Remove from saved') : t('收藏','Save')">
    <Bookmark :size="17" :fill="saved ? 'currentColor' : 'none'" />
  </button>
</template>
