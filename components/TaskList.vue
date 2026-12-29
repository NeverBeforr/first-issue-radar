<script setup lang="ts">
import { MessageSquare, ExternalLink } from 'lucide-vue-next'
import type { Row } from '~/utils/issues'
import { usePulseLocale } from '~/utils/locale'
defineProps<{ items: Row[], currentId?: string, now: number, saved: Set<string> }>()
defineEmits<{ select: [row: Row], save: [row: Row] }>()
const { text, t, ago, absolute } = usePulseLocale()
</script>

<template>
  <ul class="items">
    <li v-for="item in items" :key="item.id" :class="{ chosen: currentId === item.id }">
      <div class="entry-top">
        <a class="task-source" target="_blank" rel="noopener noreferrer" :href="item.repo.url">{{ item.repo.full_name }}</a>
        <a class="num mono" target="_blank" rel="noopener noreferrer" :href="item.url">#{{ item.number }} <ExternalLink :size="12"/></a>
        <SaveButton :saved="saved.has(item.id)" class="ml-auto" @click="$emit('save',item)" />
      </div>
      <button class="entry" :aria-current="currentId === item.id" :data-number="item.number" :data-repo="item.repo.full_name"
        @click="$emit('select',item)">
        <strong>{{ item.title }}</strong>
        <span class="entry-bottom">
          <StatusMark :status="item.status"/>
          <span class="lang"><i></i>{{ text(item.repo.language) }}</span>
          <span>{{ text(item.kind) }}</span>
          <span>{{ text(item.difficulty) }}</span>
          <span class="ml-auto flex items-center gap-1"><MessageSquare :size="14"/>{{ item.comments_count }}</span>
        </span>
        <span class="brief-reason">
          <span>{{ text(item.reason) }}</span>
          <time :datetime="item.updated_at" :title="absolute(item.updated_at)">{{ t('更新 ','Updated ') }}{{ ago(item.updated_at,now) }}</time>
        </span>
      </button>
    </li>
  </ul>
</template>
