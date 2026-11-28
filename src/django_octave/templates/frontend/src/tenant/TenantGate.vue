<script setup lang="ts">
import { t } from '../lib/messages'
import { chooseTenant, loadTenants, useTenant } from './store'

// Shown instead of the pages while no tenant is chosen: loading, failed, none, or a choice.
const { tenants, status } = useTenant()
</script>

<template>
  <div class="mx-auto flex max-w-md flex-col items-center gap-4 py-12 text-center">
    <UIcon v-if="status === 'idle' || status === 'loading'" name="i-lucide-loader-circle" class="size-6 animate-spin text-muted" />
    <template v-else-if="status === 'error'">
      <UAlert color="error" variant="subtle" :title="t('tenant.loadFailed')" class="w-full" />
      <UButton @click="loadTenants">{{ t('tenant.retry') }}</UButton>
    </template>
    <UAlert v-else-if="tenants.length === 0" color="warning" variant="subtle" :title="t('tenant.none')" class="w-full" />
    <template v-else>
      <h2 class="text-lg font-semibold text-highlighted">{{ t('tenant.choose') }}</h2>
      <UButton
        v-for="tenant in tenants"
        :key="tenant.id"
        color="neutral"
        variant="outline"
        block
        icon="i-lucide-building-2"
        @click="chooseTenant(tenant.id)"
      >
        {{ tenant.name }}
      </UButton>
    </template>
  </div>
</template>
