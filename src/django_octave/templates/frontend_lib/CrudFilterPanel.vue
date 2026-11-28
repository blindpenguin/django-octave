<!-- django-octave:lib 3 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import {
  FILTER_SEARCH_MIN,
  type FilterDefinition,
  isFilterActive,
  visibleFilterOptions,
} from './filters'
import { t } from './messages'

// Two steps: pick a filter, then its values. Used in the popover (wide screens) and the
// bottom sheet (phones). `start` opens a filter's values directly (from a badge).
const props = defineProps<{ filters: FilterDefinition[]; start?: string | null }>()
const emit = defineEmits<{ update: [key: string, value: string[]]; close: [] }>()

const step = ref<string | null>(props.start ?? null)
watch(
  () => props.start,
  (value) => {
    step.value = value ?? null
  },
)

const current = computed(() => props.filters.find((filter) => filter.key === step.value) ?? null)
const available = computed(() => props.filters.filter((filter) => !isFilterActive(filter)))

const typeGroups = computed(() => [
  {
    id: 'types',
    items: available.value.map((filter) => ({
      label: filter.label,
      icon: 'i-lucide-list-filter',
      onSelect: () => {
        step.value = filter.key
      },
    })),
  },
])

const searchTerm = ref('')
watch(step, () => {
  searchTerm.value = ''
})

const selectedValues = computed(() => current.value?.value ?? [])
const searchable = computed(() => (current.value?.options.length ?? 0) > FILTER_SEARCH_MIN)
const visible = computed(() =>
  visibleFilterOptions(current.value?.options ?? [], selectedValues.value, searchTerm.value),
)
// Filtered here (not by the palette), so the limit and the hint agree.
const optionGroups = computed(() => [
  { id: 'options', ignoreFilter: true, items: visible.value.options.map((option) => ({ ...option })) },
])
const selected = computed(() => {
  const filter = current.value
  if (!filter) return undefined
  const items = filter.options.filter((option) => selectedValues.value.includes(option.value))
  return filter.kind === 'multi' ? items : items[0]
})

/** Option values of the palette's selection (one item, or a list when multiple). */
function chosen(value: unknown): string[] {
  const items: unknown[] = Array.isArray(value) ? value : value ? [value] : []
  return items.flatMap((item) =>
    typeof item === 'object' && item !== null && 'value' in item && typeof item.value === 'string'
      ? [item.value]
      : [],
  )
}

function onSelect(value: unknown) {
  const filter = current.value
  if (!filter) return
  const values = chosen(value)
  if (filter.kind === 'multi') {
    emit('update', filter.key, values)
    return
  }
  if (values[0]) {
    emit('update', filter.key, [values[0]])
    emit('close')
  }
}
</script>

<template>
  <div class="flex max-h-[min(28rem,70dvh)] flex-col" data-testid="filter-panel">
    <UCommandPalette
      v-if="!current"
      :groups="typeGroups"
      :input="false"
      :placeholder="t('list.filterBy')"
      :aria-label="t('list.filterBy')"
      class="min-h-0 flex-1"
    >
      <template #empty>
        <p class="px-3 py-4 text-sm text-muted">{{ t('list.noFilters') }}</p>
      </template>
    </UCommandPalette>

    <template v-else>
      <div class="flex items-center gap-1 border-b border-default px-1 py-1">
        <UButton
          color="neutral"
          variant="ghost"
          size="sm"
          icon="i-lucide-arrow-left"
          :aria-label="t('list.back')"
          @click="step = null"
        />
        <UIcon name="i-lucide-list-filter" class="size-4 shrink-0 text-muted" aria-hidden="true" />
        <span class="min-w-0 flex-1 truncate text-sm font-medium text-highlighted">{{ current.label }}</span>
        <UButton
          v-if="current.kind === 'multi'"
          size="sm"
          color="neutral"
          variant="link"
          :label="t('list.done')"
          @click="emit('close')"
        />
      </div>
      <UCommandPalette
        v-model:search-term="searchTerm"
        :model-value="selected"
        :multiple="current.kind === 'multi'"
        :groups="optionGroups"
        :input="searchable ? { placeholder: t('list.search') } : false"
        by="value"
        :aria-label="current.label"
        class="min-h-0 flex-1"
        @update:model-value="onSelect"
      />
      <p
        v-if="visible.hidden"
        class="border-t border-default px-3 py-2 text-xs text-muted"
        data-testid="filter-more"
      >
        {{ t('list.moreResults', { count: visible.hidden }) }}
      </p>
    </template>
  </div>
</template>
