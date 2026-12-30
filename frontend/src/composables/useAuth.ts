import { ref } from 'vue'
import { api } from '../api'

export interface AuthUser {
  id: string
  username: string
  display_name: string
  device_label: string
  is_admin: boolean
  token_version?: number
  created_at?: string
  updated_at?: string
}

interface AuthStatusResp {
  ok: boolean
  authenticated: boolean
  no_auth?: boolean
  user: AuthUser | null
  db_driver?: string
  token_ttl_days?: number
}

const user = ref<AuthUser | null>(null)
const authenticated = ref(true)
const noAuth = ref(true)
const checked = ref(false)
const dbDriver = ref('postgresql')

let inflightCheck: Promise<boolean> | null = null

interface BootWindow extends Window {
  __so101AuthBoot?: Promise<AuthStatusResp | null>
}

export function getAuthCheckedSync(): boolean | null {
  return checked.value ? authenticated.value : null
}

export async function ensureAuthChecked(force = false): Promise<boolean> {
  if (checked.value && !force) return authenticated.value
  if (inflightCheck && !force) return inflightCheck
  inflightCheck = (async () => {
    try {
      let res: AuthStatusResp | null = null
      const bootWin = typeof window !== 'undefined' ? (window as BootWindow) : null
      if (!force && bootWin?.__so101AuthBoot) {
        const bootPromise = bootWin.__so101AuthBoot
        bootWin.__so101AuthBoot = undefined
        res = await bootPromise
      }
      if (!res) {
        res = await api<AuthStatusResp>('/api/auth/status')
      }
      noAuth.value = Boolean(res.no_auth ?? true)
      authenticated.value = Boolean(res.authenticated || noAuth.value)
      user.value = res.user || null
      if (res.db_driver) dbDriver.value = res.db_driver
    } catch {
      authenticated.value = true
    } finally {
      checked.value = true
      inflightCheck = null
    }
    return authenticated.value
  })()
  return inflightCheck
}

export function clearAuthState(): void {
  // 免登录模式下保持可用会话，不强制退回登录页
  checked.value = true
}

export function useAuth() {
  return {
    user,
    authenticated,
    noAuth,
    checked,
    dbDriver,
    ensureAuthChecked,
    clearAuthState,
  }
}
