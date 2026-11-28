// django-octave:lib 4
import { type Ref, ref, watch } from 'vue'

import { t } from './messages'
import { type CrudRecord, type QueryParams, useCrudResource } from './useCrudResource'

/**
 * The rows of a list, loaded a page at a time. A change of `params` starts again at page 1;
 * an answer to an older request is ignored; a failed request keeps the rows already shown.
 */
export function useCrudList(collection: string, params: Ref<QueryParams>) {
  const { page } = useCrudResource(collection)
  const items = ref<CrudRecord[]>([])
  const total = ref(0)
  const hasMore = ref(false)
  const loading = ref(true)
  const loadingMore = ref(false)
  const error = ref('')
  let current = 0
  let nextPage = 2

  function fail(e: unknown) {
    error.value = e instanceof Error ? e.message : t('list.loadFailed')
  }

  async function reload() {
    const request = ++current
    loading.value = true
    error.value = ''
    try {
      const result = await page({ ...params.value, page: 1 })
      if (request !== current) return
      items.value = result.items
      total.value = result.count
      hasMore.value = result.hasNext
      nextPage = 2
    } catch (e) {
      if (request === current) fail(e)
    } finally {
      if (request === current) loading.value = false
    }
  }

  async function loadMore() {
    if (!hasMore.value || loadingMore.value) return
    const request = current
    loadingMore.value = true
    try {
      const result = await page({ ...params.value, page: nextPage })
      if (request !== current) return
      items.value = [...items.value, ...result.items]
      total.value = result.count
      hasMore.value = result.hasNext
      nextPage += 1
    } catch (e) {
      if (request === current) fail(e)
    } finally {
      loadingMore.value = false
    }
  }

  watch(() => JSON.stringify(params.value), reload, { immediate: true })

  return { items, total, hasMore, loading, loadingMore, error, loadMore, reload }
}
