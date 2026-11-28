<!-- django-octave:lib 1 -->
<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { fieldLabel } from './labels'
import type { CrudConfig } from './types'
import { type CrudRecord, useCrudResource } from './useCrudResource'

const props = defineProps<{ config: CrudConfig; id: string | number }>()
const emit = defineEmits<{ edit: []; deleted: [] }>()

const { retrieve, remove } = useCrudResource(props.config.collection)
const item = ref<CrudRecord | null>(null)
const error = ref('')
const loading = ref(true)
const deleting = ref(false)
const confirmOpen = ref(false)

onMounted(async () => {
  try {
    item.value = await retrieve(props.id)
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Failed to load'
  } finally {
    loading.value = false
  }
})

async function onDelete() {
  deleting.value = true
  try {
    await remove(props.id)
    emit('deleted')
  } catch (e) {
    error.value = e instanceof Error ? e.message : 'Delete failed'
    confirmOpen.value = false
  } finally {
    deleting.value = false
  }
}
</script>

<template>
  <div>
    <div class="mb-4 flex items-center justify-between gap-4">
      <h1 class="text-2xl font-semibold text-highlighted">{{ config.name }} Detail</h1>
      <div class="flex gap-2">
        <slot name="actions">
          <UButton variant="outline" @click="emit('edit')">Edit</UButton>
          <UButton color="error" variant="soft" @click="confirmOpen = true">Delete</UButton>
        </slot>
      </div>
    </div>
    <UAlert v-if="error" color="error" :title="error" class="mb-4" />
    <UCard>
      <div v-if="loading" class="text-muted">Loading…</div>
      <dl v-else-if="item" class="grid gap-3 sm:grid-cols-2">
        <div v-for="field in config.fields" :key="field.name">
          <dt class="text-sm text-muted">{{ fieldLabel(field) }}</dt>
          <dd class="font-medium">
            <slot :name="`field-${field.name}`" :field="field" :item="item">
              {{ item[field.name] ?? '—' }}
            </slot>
          </dd>
        </div>
      </dl>
    </UCard>
    <UModal v-model:open="confirmOpen">
      <template #content>
        <div class="space-y-4 p-4">
          <p>Delete this {{ config.name }}? This cannot be undone.</p>
          <div class="flex justify-end gap-2">
            <UButton variant="ghost" @click="confirmOpen = false">Cancel</UButton>
            <UButton color="error" :loading="deleting" @click="onDelete">Delete</UButton>
          </div>
        </div>
      </template>
    </UModal>
  </div>
</template>
