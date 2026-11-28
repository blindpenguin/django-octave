<!-- django-octave:lib 2 -->
<script setup lang="ts">
import { ref } from 'vue'

import CrudFilterButton from './CrudFilterButton.vue'
import CrudSearchInput from './CrudSearchInput.vue'
import CrudSortButton from './CrudSortButton.vue'
import type { FilterDefinition } from './filters'
import type { SortOption } from './types'

// One row above a list: search, "Filter" and "Sort". A control is left out when the model
// has nothing for it.
defineProps<{
  search: boolean
  q: string
  filters: FilterDefinition[]
  sorts: SortOption[]
  sort: string
}>()
const emit = defineEmits<{
  'update:q': [q: string]
  'update:filter': [key: string, value: string[]]
  'update:sort': [value: string]
}>()

const filterButton = ref<InstanceType<typeof CrudFilterButton> | null>(null)

/** Opens the filter panel, at a filter's values when a key is given (from a badge). */
function openFilter(key: string | null = null) {
  filterButton.value?.open(key)
}

defineExpose({ openFilter })
</script>

<template>
  <div v-if="search || filters.length || sorts.length" class="flex items-center gap-2">
    <CrudSearchInput v-if="search" :q="q" class="min-w-0 flex-1" @update="emit('update:q', $event)" />
    <div v-else class="flex-1" />
    <CrudFilterButton
      v-if="filters.length"
      ref="filterButton"
      :filters="filters"
      @update="(key, value) => emit('update:filter', key, value)"
    />
    <CrudSortButton
      v-if="sorts.length"
      :value="sort"
      :options="sorts"
      @update="emit('update:sort', $event)"
    />
  </div>
</template>
