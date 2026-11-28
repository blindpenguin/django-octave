<script setup lang="ts">
import { computed } from 'vue'

import { t } from '../lib/messages'
import { chooseTenant, useTenant } from './store'

// Shows the current tenant. With one tenant it is a plain label; with several it opens a menu.
const { tenants, tenantId } = useTenant()

const current = computed(() => tenants.value.find((tenant) => tenant.id === tenantId.value))
const items = computed(() => [
  tenants.value.map((tenant) => ({
    label: tenant.name,
    type: 'checkbox' as const,
    checked: tenant.id === tenantId.value,
    onUpdateChecked: () => chooseTenant(tenant.id),
  })),
])
</script>

<template>
  <template v-if="current">
    <UDropdownMenu v-if="tenants.length > 1" :items="items" :content="{ align: 'end' }">
      <UButton
        color="neutral"
        variant="ghost"
        icon="i-lucide-building-2"
        trailing-icon="i-lucide-chevron-down"
        :aria-label="t('tenant.switch')"
      >
        <span class="hidden sm:inline truncate max-w-40">{{ current.name }}</span>
      </UButton>
    </UDropdownMenu>
    <span v-else class="inline-flex items-center gap-1.5 px-2 text-sm text-muted">
      <UIcon name="i-lucide-building-2" class="size-4" />
      <span class="hidden sm:inline truncate max-w-40">{{ current.name }}</span>
    </span>
  </template>
</template>
