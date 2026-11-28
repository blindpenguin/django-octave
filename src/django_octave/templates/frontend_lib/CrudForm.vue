<!-- django-octave:lib 4 -->
<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'

import { ApiError } from '../api/client'
import { fieldLabel } from './labels'
import { t } from './messages'
import type { CrudConfig, FieldConfig } from './types'
import { type CrudRecord, type SelectOption, useCrudResource } from './useCrudResource'

const props = defineProps<{
  config: CrudConfig
  /** Edit the record with this id; create a new one when absent. */
  id?: string | number
}>()
const emit = defineEmits<{ saved: [record: CrudRecord]; cancel: []; saving: [value: boolean] }>()

const { retrieve, create, update, options } = useCrudResource(props.config.collection)

const writable = props.config.fields.filter((f) => f.kind !== 'readonly')

function empty(field: FieldConfig): unknown {
  if (field.kind === 'boolean') return false
  if (field.kind === 'number' || field.kind === 'decimal' || field.kind === 'fk') return null
  return ''
}

const values = reactive<CrudRecord>(Object.fromEntries(writable.map((f) => [f.name, empty(f)])))
const selectOptions = reactive<Record<string, SelectOption[]>>({})
const error = ref('')
const fieldErrors = ref<Record<string, string>>({})
const loading = ref(props.id != null)
const saving = ref(false)
watch(saving, (value) => emit('saving', value))

function inputType(kind: FieldConfig['kind']): string {
  if (kind === 'number' || kind === 'decimal') return 'number'
  if (kind === 'email') return 'email'
  if (kind === 'date') return 'date'
  if (kind === 'datetime') return 'datetime-local'
  return 'text'
}

function fail(e: unknown, fallback: string) {
  if (e instanceof ApiError) {
    error.value = e.message
    fieldErrors.value = e.fields
  } else {
    error.value = e instanceof Error ? e.message : fallback
  }
}

onMounted(async () => {
  for (const field of writable) {
    if (field.kind === 'fk' && field.relation) {
      try {
        selectOptions[field.name] = await options(field.relation)
      } catch {
        selectOptions[field.name] = []
      }
    }
  }
  if (props.id != null) {
    try {
      const item = await retrieve(props.id)
      for (const field of writable) values[field.name] = item[field.name]
    } catch (e) {
      fail(e, t('crud.loadFailed'))
    } finally {
      loading.value = false
    }
  }
})

async function onSubmit() {
  error.value = ''
  fieldErrors.value = {}
  saving.value = true
  try {
    const saved =
      props.id != null ? await update(props.id, { ...values }) : await create({ ...values })
    emit('saved', saved)
  } catch (e) {
    fail(e, t('crud.saveFailed'))
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div>
    <UAlert v-if="error" color="error" :title="error" class="mb-4" />
    <div v-if="loading" class="text-muted">{{ t('common.loading') }}</div>
    <form v-else class="grid grid-cols-1 gap-4" @submit.prevent="onSubmit">
      <template v-for="field in writable" :key="field.name">
        <slot :name="`field-${field.name}`" :field="field" :values="values" :error="fieldErrors[field.name]">
          <UFormField
            :label="fieldLabel(config, field)"
            :name="field.name"
            :error="fieldErrors[field.name]"
            :required="field.required"
            class="w-full"
          >
            <UCheckbox v-if="field.kind === 'boolean'" v-model="values[field.name] as boolean" />
            <UTextarea
              v-else-if="field.kind === 'text'"
              v-model="values[field.name] as string"
              class="w-full"
            />
            <USelect
              v-else-if="field.kind === 'fk'"
              v-model="values[field.name] as number | string"
              :items="selectOptions[field.name] ?? []"
              value-key="value"
              label-key="label"
              :placeholder="t('crud.select')"
              class="w-full"
            />
            <UInput
              v-else
              v-model="values[field.name] as string"
              :type="inputType(field.kind)"
              class="w-full"
            />
          </UFormField>
        </slot>
      </template>
      <div class="flex gap-2">
        <slot name="actions" :saving="saving">
          <UButton type="submit" :loading="saving">{{ t('common.save') }}</UButton>
          <UButton variant="ghost" type="button" @click="emit('cancel')">{{
            t('common.cancel')
          }}</UButton>
        </slot>
      </div>
    </form>
  </div>
</template>
