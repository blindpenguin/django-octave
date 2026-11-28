<!-- django-octave:lib 2 -->
<script setup lang="ts">
import type { DropdownMenuItem } from '@nuxt/ui'
import { computed } from 'vue'

import { t } from './messages'
import type { SortOption } from './types'

// "Sort: Title (A to Z)" button with the sort options; the current one is checked.
const props = defineProps<{ value: string; options: SortOption[] }>()
const emit = defineEmits<{ update: [value: string] }>()

const label = computed(() =>
  t('sortBy', {
    name: props.options.find((option) => option.value === props.value)?.label ?? t('sortDefault'),
  }),
)
const items = computed<DropdownMenuItem[]>(() =>
  props.options.map((option) => ({
    label: option.label,
    type: 'checkbox' as const,
    checked: option.value === props.value,
    onUpdateChecked: () => emit('update', option.value),
  })),
)
</script>

<template>
  <UDropdownMenu :items="items" :content="{ align: 'end' }">
    <!-- Icon only on phones: the label is hidden but stays the accessible name. -->
    <UButton
      color="neutral"
      variant="outline"
      icon="i-lucide-arrow-down-wide-narrow"
      :label="label"
      :aria-label="label"
      :ui="{ label: 'hidden sm:inline' }"
    />
  </UDropdownMenu>
</template>
