import { readonly, ref, watch } from 'vue'

import { apiJson } from '../api/client'
import { isAuthenticated } from '../auth/tokens'
import { clearTenantId, setTenantId, tenantId } from './id'

export type Tenant = { id: string; name: string; slug: string; role: 'owner' | 'member' }
export type TenantStatus = 'idle' | 'loading' | 'ready' | 'error'

const tenants = ref<Tenant[]>([])
const status = ref<TenantStatus>('idle')

/**
 * Load the user's tenants, then settle the choice: keep the remembered tenant if it is
 * still in the list, take the only one, or leave it empty so the user is asked.
 */
export async function loadTenants(): Promise<void> {
  status.value = 'loading'
  try {
    tenants.value = await apiJson<Tenant[]>('/api/tenants/')
  } catch {
    status.value = 'error'
    return
  }
  const current = tenantId.value
  if (current && !tenants.value.some((tenant) => tenant.id === current)) {
    clearTenantId()
  }
  if (!tenantId.value && tenants.value.length === 1) {
    setTenantId(tenants.value[0]!.id)
  }
  status.value = 'ready'
}

export function chooseTenant(id: string): void {
  if (tenants.value.some((tenant) => tenant.id === id)) {
    setTenantId(id)
  }
}

// The server refused the remembered tenant (membership removed): ask again.
watch(tenantId, (id) => {
  if (id === null && status.value === 'ready' && isAuthenticated()) {
    void loadTenants()
  }
})

export function useTenant() {
  return { tenants: readonly(tenants), status: readonly(status), tenantId: readonly(tenantId) }
}
