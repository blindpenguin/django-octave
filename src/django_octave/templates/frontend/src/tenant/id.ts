import { ref } from 'vue'

const TENANT_KEY = 'octave_tenant'

function read(): string | null {
  try {
    return localStorage.getItem(TENANT_KEY)
  } catch {
    return null // storage blocked: the choice then lasts for this page session only
  }
}

/** The chosen tenant id (reactive). Kept apart from the store so `api/client.ts` can import it. */
export const tenantId = ref<string | null>(read())

export function getTenantId(): string | null {
  return tenantId.value
}

export function setTenantId(id: string): void {
  tenantId.value = id
  try {
    localStorage.setItem(TENANT_KEY, id)
  } catch {
    // keep the in-memory choice
  }
}

export function clearTenantId(): void {
  tenantId.value = null
  try {
    localStorage.removeItem(TENANT_KEY)
  } catch {
    // nothing to clear
  }
}
