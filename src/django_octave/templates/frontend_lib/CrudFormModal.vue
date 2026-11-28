<!-- django-octave:lib 4 -->
<script setup lang="ts">
import { useToast } from '@nuxt/ui/composables'
import { computed, ref, resolveComponent, watch } from 'vue'

import CrudForm from './CrudForm.vue'
import { modelName } from './labels'
import { t } from './messages'
import type { CrudConfig } from './types'
import type { CrudRecord } from './useCrudResource'

// The form of a model in a dialog (wide screens) or a bottom sheet (phones). Create when
// `id` is absent, edit when it is set. The page decides when it opens and what to refresh.
const props = defineProps<{ config: CrudConfig; id?: string | number }>()
const open = defineModel<boolean>('open', { default: false })
const emit = defineEmits<{ saved: [record: CrudRecord] }>()

const toast = useToast()
const saving = ref(false)

// The same breakpoint as the filter panel (lg), decided each time the dialog opens.
const wide = ref(true)
watch(open, (value) => {
  if (value) wide.value = window.matchMedia('(min-width: 1024px)').matches
})
const shell = computed(() => resolveComponent(wide.value ? 'UModal' : 'UDrawer'))

const title = computed(() =>
  t(props.id != null ? 'crud.edit' : 'crud.new', { name: modelName(props.config) }),
)

function onSaved(record: CrudRecord) {
  open.value = false
  toast.add({ title: t('crud.saved'), color: 'success' })
  emit('saved', record)
}
</script>

<template>
  <component :is="shell" v-model:open="open" :title="title" :dismissible="!saving">
    <template #body>
      <!-- Mounted only while open: a new record always starts empty. -->
      <CrudForm
        v-if="open"
        :config="config"
        :id="id"
        @saved="onSaved"
        @cancel="open = false"
        @saving="saving = $event"
      >
        <template v-for="(_, name) in $slots" #[name]="slotProps" :key="name">
          <slot :name="name" v-bind="slotProps ?? {}" />
        </template>
      </CrudForm>
    </template>
  </component>
</template>
