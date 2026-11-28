<!-- django-octave:lib 3 -->
<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import { type FilterDefinition, isFilterActive } from './filters'
import CrudFilterPanel from './CrudFilterPanel.vue'
import { t } from './messages'

// "Filter" button with the number of active filters. The panel opens in a popover on wide
// screens and in a bottom sheet on phones. `open(key)` starts at a filter's values (badges).
const props = defineProps<{ filters: FilterDefinition[] }>()
const emit = defineEmits<{ update: [key: string, value: string[]] }>()

const popoverOpen = ref(false)
const drawerOpen = ref(false)
const start = ref<string | null>(null)
const activeCount = computed(() => props.filters.filter(isFilterActive).length)
const name = computed(() =>
  activeCount.value ? t('list.filterActive', { count: activeCount.value }) : t('list.filter'),
)

function open(key: string | null = null) {
  start.value = key
  // The same breakpoint as the two triggers below (lg).
  if (window.matchMedia('(min-width: 1024px)').matches) popoverOpen.value = true
  else drawerOpen.value = true
}

function close() {
  popoverOpen.value = false
  drawerOpen.value = false
}

// Opening from the button itself starts at the list of filters.
watch([popoverOpen, drawerOpen], ([popover, drawer]) => {
  if (!popover && !drawer) start.value = null
})

defineExpose({ open })
</script>

<template>
  <div class="hidden lg:block">
    <UPopover v-model:open="popoverOpen" :content="{ align: 'start' }" :ui="{ content: 'w-80' }">
      <UButton
        color="neutral"
        variant="outline"
        icon="i-lucide-list-filter"
        :label="t('list.filter')"
        :aria-label="name"
        @click="start = null"
      >
        <template v-if="activeCount" #trailing>
          <UBadge :label="String(activeCount)" size="sm" />
        </template>
      </UButton>
      <template #content>
        <CrudFilterPanel
          :filters="filters"
          :start="start"
          @update="(key, value) => emit('update', key, value)"
          @close="close"
        />
      </template>
    </UPopover>
  </div>
  <div class="lg:hidden">
    <UDrawer v-model:open="drawerOpen" :title="t('list.filter')">
      <UButton
        color="neutral"
        variant="outline"
        icon="i-lucide-list-filter"
        :aria-label="name"
        @click="start = null"
      >
        <template v-if="activeCount" #trailing>
          <UBadge :label="String(activeCount)" size="sm" />
        </template>
      </UButton>
      <template #body>
        <CrudFilterPanel
          :filters="filters"
          :start="start"
          @update="(key, value) => emit('update', key, value)"
          @close="close"
        />
      </template>
    </UDrawer>
  </div>
</template>
