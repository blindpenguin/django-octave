<!-- django-octave:lib 3 -->
<script setup lang="ts">
import { computed } from 'vue'

import { i18n, localeOptions, setLocale } from '../i18n'
import { t } from './messages'

// Language picker. It shows nothing when the app has only one language.
const items = computed(() => [
  localeOptions.map((option) => ({
    label: option.name,
    type: 'checkbox' as const,
    checked: option.code === i18n.global.locale.value,
    onUpdateChecked: () => setLocale(option.code),
  })),
])
</script>

<template>
  <UDropdownMenu v-if="localeOptions.length > 1" :items="items" :content="{ align: 'end' }">
    <UButton
      color="neutral"
      variant="ghost"
      icon="i-lucide-languages"
      :aria-label="t('nav.language')"
    />
  </UDropdownMenu>
</template>
