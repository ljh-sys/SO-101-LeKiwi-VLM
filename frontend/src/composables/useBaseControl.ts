import { ref } from 'vue'
import { api } from '../api'

export interface WheelTelemetry {
  id: number
  name: string
  online: boolean
  present_speed: number
  load_percent: number
  voltage_v: number | null
  temperature_c: number | null
  operating_mode: number | null
  error: string | null
}

export interface BaseSafety {
  max_linear_vel: number
  max_angular_vel: number
  max_raw_speed: number
  acceleration: number
  linear_ramp_mps2: number
  angular_ramp_radps2: number
  watchdog_timeout_ms: number
}

export interface BaseStatus {
  connected: boolean
  port: string
  baud: number
  error: string | null
  estop: boolean
  torque_enabled: boolean
  watchdog_triggered: boolean
  target: { vx: number; vy: number; omega: number }
  commanded: { vx: number; vy: number; omega: number; raw: [number, number, number] }
  actual: { vx: number; vy: number; omega: number }
  wheels: WheelTelemetry[]
  health: {
    level: 'ok' | 'warn' | 'critical'
    alerts: string[]
    min_voltage: number | null
    max_temperature: number | null
  }
  safety: BaseSafety
}

export interface BaseConfig {
  serial: { port: string; baud: number; auto_connect: boolean }
  wheels: {
    left_id: number
    back_id: number
    right_id: number
    left_invert: boolean
    back_invert: boolean
    right_invert: boolean
  }
  kinematics: {
    wheel_radius_m: number
    base_radius_m: number
    angles_deg: number[]
    angle_offset_deg: number
  }
  safety: BaseSafety
  camera: {
    device: string
    name_hint: string
    width: number
    height: number
    fps: number
    rotate: number
  }
}

export interface BaseCameraInfo {
  device: string | null
  name: string
  width: number
  height: number
  fps: number
  rotate?: number
  cameras: Array<{ device: string; name: string; recommended: string }>
}

export interface BusScanRow {
  id: number
  online: boolean
  present_speed: number
  load_percent: number
  voltage_v: number | null
  temperature_c: number | null
  operating_mode: number | null
  error: string | null
  role: 'arm' | 'wheel' | 'other'
}

const status = ref<BaseStatus>({
  connected: false,
  port: '/dev/ttyACM0',
  baud: 1000000,
  error: null,
  estop: false,
  torque_enabled: true,
  watchdog_triggered: false,
  target: { vx: 0, vy: 0, omega: 0 },
  commanded: { vx: 0, vy: 0, omega: 0, raw: [0, 0, 0] },
  actual: { vx: 0, vy: 0, omega: 0 },
  wheels: [
    { id: 7, name: '左轮', online: false, present_speed: 0, load_percent: 0, voltage_v: null, temperature_c: null, operating_mode: null, error: null },
    { id: 8, name: '后轮', online: false, present_speed: 0, load_percent: 0, voltage_v: null, temperature_c: null, operating_mode: null, error: null },
    { id: 9, name: '右轮', online: false, present_speed: 0, load_percent: 0, voltage_v: null, temperature_c: null, operating_mode: null, error: null },
  ],
  health: { level: 'ok', alerts: [], min_voltage: null, max_temperature: null },
  safety: {
    max_linear_vel: 0.5,
    max_angular_vel: 2.0,
    max_raw_speed: 3000,
    acceleration: 50,
    linear_ramp_mps2: 1.4,
    angular_ramp_radps2: 5.0,
    watchdog_timeout_ms: 350,
  },
})

const wsConnected = ref(false)
const connecting = ref(false)

let ws: WebSocket | null = null
let reconnectTimer: ReturnType<typeof setTimeout> | null = null
let refCount = 0

function openSocket(): void {
  if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) return
  const proto = location.protocol === 'https:' ? 'wss:' : 'ws:'
  const sock = new WebSocket(`${proto}//${location.host}/ws/base`)
  ws = sock

  sock.onopen = () => {
    wsConnected.value = true
  }
  sock.onmessage = (evt) => {
    try {
      const msg = JSON.parse(evt.data)
      if (msg?.type === 'state' && msg.data) {
        status.value = msg.data
      }
    } catch {
      // ignore
    }
  }
  sock.onclose = () => {
    wsConnected.value = false
    if (ws === sock) ws = null
    if (refCount > 0) {
      reconnectTimer = setTimeout(openSocket, 1200)
    }
  }
  sock.onerror = () => {
    sock.close()
  }
}

export function retainBaseSocket(): void {
  refCount += 1
  if (refCount === 1) {
    void refreshBaseStatus().catch(() => {})
    openSocket()
  }
}

export function releaseBaseSocket(): void {
  refCount = Math.max(0, refCount - 1)
  if (refCount === 0) {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
    if (ws) {
      ws.close()
      ws = null
    }
  }
}

export async function refreshBaseStatus(): Promise<BaseStatus> {
  const st = await api<BaseStatus>('/api/base/status')
  status.value = st
  return st
}

export async function connectBaseSerial(port?: string, baud?: number): Promise<BaseStatus> {
  connecting.value = true
  try {
    const st = await api<BaseStatus>('/api/base/connect', 'POST', port || baud ? { port, baud } : {})
    status.value = st
    return st
  } finally {
    connecting.value = false
  }
}

export async function disconnectBaseSerial(): Promise<BaseStatus> {
  const st = await api<BaseStatus>('/api/base/disconnect', 'POST')
  status.value = st
  return st
}

export function sendBaseVelocity(vx: number, vy: number, omega: number): void {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ type: 'vel', vx, vy, omega }))
  } else {
    void api('/api/base/velocity', 'POST', { vx, vy, omega }).catch(() => {})
  }
}

export function sendBaseStop(): void {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ type: 'stop' }))
  } else {
    void api('/api/base/stop', 'POST').catch(() => {})
  }
}

export async function sendBasePulse(vx: number, vy: number, omega: number, durationMs: number): Promise<void> {
  await api('/api/base/pulse', 'POST', { vx, vy, omega, duration_ms: durationMs })
}

export async function triggerBaseEstop(): Promise<BaseStatus> {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ type: 'estop' }))
  }
  const st = await api<BaseStatus>('/api/base/estop', 'POST')
  status.value = st
  return st
}

export async function clearBaseEstop(): Promise<BaseStatus> {
  const st = await api<BaseStatus>('/api/base/estop/clear', 'POST')
  status.value = st
  return st
}

export async function setBaseTorque(enable: boolean): Promise<BaseStatus> {
  const st = await api<BaseStatus>('/api/base/torque', 'POST', { enable })
  status.value = st
  return st
}

export async function fetchBaseConfig(): Promise<BaseConfig> {
  return api<BaseConfig>('/api/base/config')
}

export async function saveBaseConfig(cfg: BaseConfig): Promise<BaseConfig> {
  return api<BaseConfig>('/api/base/config', 'PUT', cfg)
}

export async function fetchBaseCameraInfo(): Promise<BaseCameraInfo> {
  return api<BaseCameraInfo>('/api/base/camera/info')
}

export async function resetBaseCameraWb(device?: string | null): Promise<{ ok: boolean; device: string }> {
  return api('/api/base/camera/auto-wb', 'POST', device ? { device } : {})
}

export async function scanBaseBus(): Promise<{ ok: boolean; servos: BusScanRow[] }> {
  return api('/api/base/debug/scan')
}

export async function initBaseWheels(ids?: number[]): Promise<{ ok: boolean; results: Array<{ id: number; ok: boolean; operating_mode?: number; error?: string }> }> {
  return api('/api/base/debug/init-wheels', 'POST', ids ? { ids } : {})
}

export async function testBaseWheel(id: number, rawSpeed: number, durationMs = 450): Promise<{ ok: boolean }> {
  return api('/api/base/debug/test-wheel', 'POST', { id, raw_speed: rawSpeed, duration_ms: durationMs })
}

export async function assignBaseMotorId(targetId: number): Promise<{ old_id: number; new_id: number; verified: boolean }> {
  return api('/api/base/debug/assign-id', 'POST', { target_id: targetId })
}

export function useBaseControl() {
  return {
    status,
    wsConnected,
    connecting,
    retainBaseSocket,
    releaseBaseSocket,
    refreshBaseStatus,
    connectBaseSerial,
    disconnectBaseSerial,
    sendBaseVelocity,
    sendBaseStop,
    sendBasePulse,
    triggerBaseEstop,
    clearBaseEstop,
    setBaseTorque,
  }
}
