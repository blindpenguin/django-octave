<!-- django-octave:lib 3 -->
<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'

import { t } from './messages'

// Search field; reports the text after a short pause in typing.
const props = defineProps<{ q: string }>()
const emit = defineEmits<{ update: [q: string] }>()

const search = ref(props.q)
watch(
  () => props.q,
  (value) => {
    search.value = value
  },
)
let timer: ReturnType<typeof setTimeout> | undefined
watch(search, (value) => {
  clearTimeout(timer)
  timer = setTimeout(() => {
    if (value !== props.q) emit('update', value)
  }, 300)
})
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <UInput
    v-model="search"
    type="search"
    icon="i-lucide-search"
    :placeholder="t('list.searchPlaceholder')"
    :aria-label="t('list.searchPlaceholder')"
    maxlength="100"
    class="w-full"
  />
</template>
