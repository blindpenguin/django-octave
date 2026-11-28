<!-- django-octave:lib 3 -->
<script setup lang="ts">
import { computed } from 'vue'

import { type FilterDefinition, filterBadgeLabel, isFilterActive } from './filters'
import { t } from './messages'

// The active filters above a list: a badge opens the filter's values, × removes it,
// "Clear filters" removes all.
const props = defineProps<{ filters: FilterDefinition[] }>()
const emit = defineEmits<{ edit: [key: string]; remove: [key: string]; clear: [] }>()

const active = computed(() =>
  props.filters
    .filter(isFilterActive)
    .map((filter) => ({ key: filter.key, label: filterBadgeLabel(filter) })),
)
</script>

<template>
  <div v-if="active.length" class="flex flex-wrap items-center gap-2" data-testid="active-filters">
    <UFieldGroup v-for="item in active" :key="item.key" size="xs" class="max-w-full">
      <UButton
        color="neutral"
        variant="subtle"
        :label="item.label"
        :aria-label="t('list.edit', { name: item.label })"
        class="min-w-0"
        :ui="{ label: 'truncate' }"
        @click="emit('edit', item.key)"
      />
      <UButton
        color="neutral"
        variant="subtle"
        icon="i-lucide-x"
        :aria-label="t('list.remove', { name: item.label })"
        @click="emit('remove', item.key)"
      />
    </UFieldGroup>
    <UButton size="xs" color="neutral" variant="link" :label="t('list.clear')" @click="emit('clear')" />
  </div>
</template>
