<script setup lang="ts">
import { labels, type Status } from '~/utils/issues'
import { usePulseLocale } from '~/utils/locale'
import { CircleCheck, CircleHelp, Users, Ban } from 'lucide-vue-next'
defineProps<{ status: Status }>()
const { text } = usePulseLocale()
const symbols = { recommended: CircleCheck, confirm: CircleHelp, taken: Users, excluded: Ban }
</script>

<template>
  <span class="status" :class="status"><component :is="symbols[status]" :size="14" />{{ text(labels[status]) }}</span>
</template>
