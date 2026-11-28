<!-- django-octave:lib 1 -->
<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { recordLabel, secondaryText } from './labels'
import type { CrudConfig } from './types'
import { type CrudRecord, useCrudResource } from './useCrudResource'

const props = defineProps<{ config: CrudConfig }>()
const emit = defineEmits<{ open: [id: string | number]; create: [] }>()

const { list } = useCrudResource(props.config.collection)
const rows = ref<CrudRecord[]>([])
const error = ref('')
const loading = ref(true)

onMounted(async () => {
  try {
    rows.value = await list()
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Failed to load'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div>
    <div class="mb-4 flex items-center justify-between gap-4">
      <h1 class="text-2xl font-semibold text-highlighted">{{ config.name }}</h1>
      <slot name="actions">
        <UButton @click="emit('create')">New</UButton>
      </slot>
    </div>
    <UAlert v-if="error" color="error" :title="error" class="mb-4" />
    <div v-if="loading" class="px-1 py-3 text-muted">Loading…</div>
    <slot v-else-if="!rows.length" name="empty">
      <p class="px-1 py-6 text-muted">No {{ config.name }} yet. Use New to create one.</p>
    </slot>
    <div v-else class="divide-y divide-default overflow-hidden rounded-lg border border-default">
      <template v-for="row in rows" :key="String(row.id)">
        <slot name="row" :row="row" :open="() => emit('open', row.id as string | number)">
          <button
            type="button"
            class="flex min-h-14 w-full items-center gap-3 px-3 py-3 text-left transition-colors hover:bg-elevated/50 active:bg-elevated"
            @click="emit('open', row.id as string | number)"
          >
            <div class="min-w-0 flex-1">
              <div class="truncate font-medium text-highlighted">
                <slot name="primary" :row="row">{{ recordLabel(row, config) }}</slot>
              </div>
              <div class="truncate text-sm text-muted">
                <slot name="secondary" :row="row">{{ secondaryText(row, config) }}</slot>
              </div>
            </div>
            <UIcon name="i-lucide-chevron-right" class="size-5 shrink-0 text-dimmed" />
          </button>
        </slot>
      </template>
    </div>
  </div>
</template>
