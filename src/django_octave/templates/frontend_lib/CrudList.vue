<!-- django-octave:lib 4 -->
<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import CrudActiveFilters from './CrudActiveFilters.vue'
import CrudToolbar from './CrudToolbar.vue'
import { modelPlural, recordLabel, secondaryText, sortOptions } from './labels'
import { t } from './messages'
import type { ResolvedOption } from './filters'
import type { CrudConfig } from './types'
import { useCrudList } from './useCrudList'
import { useCrudResource } from './useCrudResource'
import { useListQuery } from './useListQuery'

const props = defineProps<{ config: CrudConfig }>()
const emit = defineEmits<{ open: [id: string | number]; create: [] }>()

const query = useListQuery(props.config)
const list = useCrudList(props.config.collection, query.apiParams)
const { options } = useCrudResource(props.config.collection)

// The values of a filter on a related collection are that collection's rows.
const relationOptions = ref<Record<string, ResolvedOption[]>>({})
onMounted(async () => {
  for (const filter of props.config.filters) {
    if (!filter.relation) continue
    try {
      const rows = await options(filter.relation)
      relationOptions.value[filter.key] = rows.map((row) => ({
        value: String(row.value),
        label: row.label,
      }))
    } catch {
      relationOptions.value[filter.key] = []
    }
  }
})

const definitions = computed(() => query.definitions(relationOptions.value))
const sorts = computed(() => sortOptions(props.config))

const toolbar = ref<InstanceType<typeof CrudToolbar> | null>(null)

// A parent that saves a record elsewhere (for example in a dialog) refreshes the list with this.
defineExpose({ reload: list.reload })

function setFilter(key: string, value: string[]) {
  void query.update({ filters: { [key]: value } })
}
</script>

<template>
  <div class="space-y-4 pb-20 lg:pb-0">
    <div class="flex items-center justify-between gap-2">
      <h1 class="text-2xl font-semibold text-highlighted">{{ modelPlural(config) }}</h1>
      <slot name="actions">
        <UButton icon="i-lucide-plus" class="hidden lg:inline-flex" :label="t('list.new')" @click="emit('create')" />
        <UButton
          icon="i-lucide-plus"
          size="xl"
          class="fixed right-4 bottom-4 z-10 rounded-full shadow-lg lg:hidden"
          :aria-label="t('list.new')"
          @click="emit('create')"
        />
      </slot>
    </div>

    <slot name="toolbar">
      <CrudToolbar
        ref="toolbar"
        :search="config.search"
        :q="query.q.value"
        :filters="definitions"
        :sorts="sorts"
        :sort="query.sort.value"
        @update:q="query.update({ q: $event })"
        @update:filter="setFilter"
        @update:sort="query.update({ sort: $event })"
      />
    </slot>

    <slot name="active-filters">
      <CrudActiveFilters
        :filters="definitions"
        @edit="toolbar?.openFilter($event)"
        @remove="setFilter($event, [])"
        @clear="query.clear()"
      />
    </slot>

    <UAlert v-if="list.error.value" color="error" :title="list.error.value" />

    <div v-if="list.loading.value && !list.items.value.length" class="px-1 py-3 text-muted">
      {{ t('list.loading') }}
    </div>
    <slot v-else-if="!list.items.value.length && !list.error.value" name="empty">
      <p class="px-1 py-6 text-muted">
        {{ query.searching.value ? t('list.noMatches') : t('list.empty', { name: modelPlural(config) }) }}
      </p>
    </slot>
    <div
      v-else-if="list.items.value.length"
      class="divide-y divide-default overflow-hidden rounded-lg border border-default transition-opacity"
      :class="{ 'opacity-60': list.loading.value }"
    >
      <template v-for="row in list.items.value" :key="String(row.id)">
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

    <slot name="footer" :shown="list.items.value.length" :total="list.total.value">
      <div v-if="list.items.value.length" class="flex flex-col items-center gap-2">
        <p class="text-sm text-muted">
          {{ t('list.shown', { shown: list.items.value.length, total: list.total.value }) }}
        </p>
        <UButton
          v-if="list.hasMore.value"
          color="neutral"
          variant="outline"
          :loading="list.loadingMore.value"
          :label="t('list.loadMore')"
          @click="list.loadMore()"
        />
      </div>
    </slot>
  </div>
</template>
