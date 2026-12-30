<script setup lang="ts">
import { ref, computed } from 'vue'
import { X, ChevronDown } from 'lucide-vue-next'
import { defaults, dimensions, isPractice, workLabel, workLabels, type Route, type Repository } from '~/utils/issues'
import { usePulseLocale } from '~/utils/locale'
const props = defineProps<{ route: Route, repos: Repository[] }>()
const emit = defineEmits<{ apply: [value: Partial<Route>] }>()
const { t, text } = usePulseLocale()
const panel = ref<HTMLDialogElement>()
const draft = ref({ ...defaults })
const languages = computed(() => Array.from(new Set(props.repos.map(r => r.language))).sort())
const areas = computed(() => Array.from(new Set(props.repos.map(r => r.area))).sort())
const names = {
  language: () => t('仓库主语言','Repository language'), area: () => t('技术方向','Category'),
  work: () => t('工作内容','Work involved'),
  kind: () => t('任务类型','Issue type'), difficulty: () => t('难度','Level'),
  age: () => t('发布时间','Created')
}
const choices = computed(() => ({
  language: languages.value, area: areas.value, work: Object.keys(workLabels), kind: ['Bug','文档','测试','增强','示例','其他'],
  difficulty: ['首次贡献','入门','进阶','暂未判断'], age: ['1','3','7','30']
}))
function open() {
  draft.value = { ...props.route }
  panel.value?.showModal()
}
function apply() {
  emit('apply', Object.fromEntries(dimensions.map(k => [k, draft.value[k]])))
  panel.value?.close()
}
defineExpose({ open })
</script>

<template>
  <dialog ref="panel" class="filters-panel" aria-labelledby="filter-heading">
    <div class="dialog-top"><h2 id="filter-heading">{{ t('筛选任务','Filter issues') }}</h2>
      <button :aria-label="t('关闭筛选','Close filters')" @click="panel?.close()"><X :size="20"/></button>
    </div>
    <form @submit.prevent="apply">
      <label v-for="key in dimensions" :key="key" class="filter-item">
        <span>{{ names[key]() }}</span>
        <select :name="key" :aria-label="names[key]()" v-model="draft[key]">
          <option value="">{{ t('不限','Any') }}</option>
          <option v-for="v in choices[key]" :key="v" :value="v">
            {{ key === 'age' ? (v === '1' ? t('近 24 小时','Last 24 hours') : t('近 '+v+' 天','Last '+v+' days')) : text(key === 'work' ? workLabel(v) : v) }}
          </option>
        </select>
        <ChevronDown :size="16"/>
      </label>
      <p class="stamp" v-if="route.practice && draft.work && !isPractice(draft.work)">
        {{ t('此工作内容不属于编程实践，应用后将关闭「仅看编程实践」。','Applying this filter will turn off “Coding tasks only”.') }}
      </p>
      <div class="filter-actions">
        <button type="button" class="secondary" @click="draft = { ...defaults }">{{ t('重置','Reset') }}</button>
        <button data-apply class="primary">{{ t('应用筛选','Apply filters') }}</button>
      </div>
    </form>
  </dialog>
</template>
