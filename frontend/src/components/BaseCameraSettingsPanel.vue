<template>
  <div class="base-cam-settings">
    <header class="section-header">
      <div class="section-title-group">
        <h1 class="section-title">底盘相机</h1>
      </div>
      <div class="section-actions">
        <a-button :loading="loading" @click="loadData">刷新设备</a-button>
        <a-button type="primary" :loading="saving" @click="onSave">保存配置</a-button>
      </div>
    </header>

    <!-- 实时预览区 -->
    <div class="cam-preview-stage">
      <img
        v-if="previewUrl && !previewErr"
        :key="previewNonce"
        :src="previewUrl"
        alt="底盘前置 RGB 预览"
        class="cam-preview-img"
        :style="{ transform: previewRotate ? `rotate(${previewRotate}deg)` : 'none' }"
        @load="previewLive = true"
        @error="onPreviewError"
      />
      <div v-else class="cam-preview-empty">
        <div class="empty-orb">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
            <path d="M10.5 6H15l1.5 2H19a2 2 0 0 1 2 2v7.5" />
            <path d="M18.5 19H5a2 2 0 0 1-2-2V10a2 2 0 0 1 2-2h2.2" />
            <path d="M3 3l18 18" />
          </svg>
        </div>
        <div class="empty-title">{{ activeDevice ? '画面连接中断' : '未检测到可用的底盘相机' }}</div>
        <div class="empty-sub">{{ activeDevice ? `设备 ${activeDevice} 暂无视频流` : '请检查底盘前置 USB RGB 摄像头连接' }}</div>
        <button type="button" class="empty-retry-btn" @click="retryPreview">重新探测</button>
      </div>

      <div v-if="activeDevice && !previewErr" class="preview-badge">
        <i class="live-dot" :class="{ on: previewLive }" />
        <span>{{ activeDevice }}</span>
      </div>
    </div>

    <div v-if="cfg" class="setting-list">
      <div class="setting-row">
        <div class="setting-row-info">
          <div class="setting-row-label">相机设备</div>
          <div class="setting-row-desc">留空将按名称关键字自动匹配前置 RGB 相机</div>
        </div>
        <div class="setting-row-control">
          <a-select
            v-model:value="cfg.camera.device"
            :options="camOptions"
            allow-clear
            placeholder="自动匹配 RGB 相机"
            style="width: 248px"
            @change="retryPreview"
          />
          <a-button @click="onResetWb">重置白平衡</a-button>
        </div>
      </div>

      <div class="setting-row">
        <div class="setting-row-info">
          <div class="setting-row-label">分辨率与帧率</div>
          <div class="setting-row-desc">推荐 640×480 @ 30fps，兼顾局域网低延迟</div>
        </div>
        <div class="setting-row-control">
          <a-select
            v-model:value="resValue"
            :options="RES_OPTIONS"
            style="width: 156px"
            @change="onResChange"
          />
        </div>
      </div>

      <div class="setting-row">
        <div class="setting-row-info">
          <div class="setting-row-label">画面旋转</div>
          <div class="setting-row-desc">底盘前置相机默认正装 0°；倒装时可选 180°</div>
        </div>
        <div class="setting-row-control">
          <a-select
            v-model:value="cfg.camera.rotate"
            :options="ROTATE_OPTIONS"
            style="width: 156px"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onActivated, onMounted, ref } from 'vue'
import {
  App as AntApp,
  Button as AButton,
  Select as ASelect,
} from 'ant-design-vue'
import { errorMessage } from '../api'
import {
  fetchBaseCameraInfo,
  fetchBaseConfig,
  resetBaseCameraWb,
  saveBaseConfig,
  type BaseCameraInfo,
  type BaseConfig,
} from '../composables/useBaseControl'

const ROTATE_STORAGE_KEY = 'lekiwi_base_cam_rotate'

const RES_OPTIONS = [
  { label: '640 × 480 (30fps)', value: '640x480@30' },
  { label: '800 × 600 (30fps)', value: '800x600@30' },
  { label: '1280 × 720 (30fps)', value: '1280x720@30' },
]

const ROTATE_OPTIONS = [
  { label: '0°（正装）', value: 0 },
  { label: '90°', value: 90 },
  { label: '180°（倒装）', value: 180 },
  { label: '270°', value: 270 },
]

const { message } = AntApp.useApp()
const cfg = ref<BaseConfig | null>(null)
const camInfo = ref<BaseCameraInfo | null>(null)
const loading = ref(false)
const saving = ref(false)
const previewLive = ref(false)
const previewErr = ref(false)
const previewNonce = ref(Date.now())
const resValue = ref('640x480@30')

const camOptions = computed(() => {
  const list = camInfo.value?.cameras || []
  return [
    { label: '自动匹配 RGB 相机', value: '' },
    ...list.map((c) => ({ label: `${c.device} · ${c.name}`, value: c.device })),
  ]
})

const activeDevice = computed(() => {
  const picked = cfg.value?.camera.device?.trim()
  return picked || camInfo.value?.device || ''
})

const previewRotate = computed(() => cfg.value?.camera.rotate ?? 0)

const previewUrl = computed(() => {
  if (!activeDevice.value || !cfg.value) return ''
  const qs = new URLSearchParams({
    device: activeDevice.value,
    width: String(cfg.value.camera.width || 640),
    height: String(cfg.value.camera.height || 480),
    fps: String(cfg.value.camera.fps || 30),
    rotate: '0',
    t: String(previewNonce.value),
  })
  return `/api/camera/stream?${qs.toString()}`
})

function onResChange(val: unknown): void {
  if (!cfg.value || typeof val !== 'string') return
  const [wh, fpsStr] = val.split('@')
  const [wStr, hStr] = (wh || '').split('x')
  const w = Number(wStr)
  const h = Number(hStr)
  const fps = Number(fpsStr)
  if (w > 0 && h > 0) {
    cfg.value.camera.width = w
    cfg.value.camera.height = h
  }
  if (fps > 0) cfg.value.camera.fps = fps
  retryPreview()
}

function onPreviewError(): void {
  previewLive.value = false
  previewErr.value = true
}

function retryPreview(): void {
  previewLive.value = false
  previewErr.value = false
  previewNonce.value = Date.now()
}

async function loadData(): Promise<void> {
  loading.value = true
  try {
    const [c, info] = await Promise.all([fetchBaseConfig(), fetchBaseCameraInfo()])
    cfg.value = c
    camInfo.value = info
    resValue.value = `${c.camera.width || 640}x${c.camera.height || 480}@${c.camera.fps || 30}`
    retryPreview()
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    loading.value = false
  }
}

async function onSave(): Promise<void> {
  if (!cfg.value) return
  saving.value = true
  try {
    cfg.value = await saveBaseConfig(cfg.value)
    try {
      localStorage.setItem(ROTATE_STORAGE_KEY, String(cfg.value.camera.rotate ?? 0))
    } catch {
      // ignore
    }
    message.success('底盘相机配置已保存')
    retryPreview()
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    saving.value = false
  }
}

async function onResetWb(): Promise<void> {
  try {
    const res = await resetBaseCameraWb(activeDevice.value || null)
    message.success(res.ok ? `已恢复 ${res.device} 自动白平衡` : '未检测到可调白平衡参数')
  } catch (err) {
    message.error(errorMessage(err))
  }
}

onMounted(() => {
  void loadData()
})

onActivated(() => {
  void loadData()
})
</script>

<style scoped>
.base-cam-settings {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.section-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid #e2e8f0;
}
.section-title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: #0f172a;
}
.section-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.cam-preview-stage {
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 9;
  max-height: 360px;
  border-radius: 14px;
  overflow: hidden;
  background:
    radial-gradient(circle at 50% 42%, rgba(30, 41, 59, 0.55) 0%, rgba(11, 17, 32, 0.96) 72%),
    radial-gradient(rgba(148, 163, 184, 0.14) 1px, transparent 1px);
  background-size: 100% 100%, 20px 20px;
  border: 1px solid rgba(15, 23, 42, 0.08);
}

.cam-preview-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
  transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}

.cam-preview-empty {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 20px;
  text-align: center;
}

.empty-orb {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.12);
  color: #94a3b8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 4px;
}
.empty-orb svg {
  width: 22px;
  height: 22px;
}
.empty-title {
  font-size: 14px;
  font-weight: 600;
  color: #f1f5f9;
}
.empty-sub {
  font-size: 12px;
  color: #94a3b8;
}
.empty-retry-btn {
  margin-top: 6px;
  height: 30px;
  padding: 0 14px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  background: rgba(255, 255, 255, 0.92);
  color: #0f172a;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.preview-badge {
  position: absolute;
  left: 12px;
  top: 12px;
  height: 26px;
  padding: 0 10px;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.68);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.14);
  color: #f8fafc;
  font-size: 11.5px;
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, monospace);
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.live-dot {
  width: 6.5px;
  height: 6.5px;
  border-radius: 50%;
  background: #64748b;
}
.live-dot.on {
  background: #10b981;
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.26);
}

.setting-list {
  display: flex;
  flex-direction: column;
}
.setting-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 0;
  border-bottom: 1px solid #f1f5f9;
}
.setting-row-info {
  min-width: 0;
}
.setting-row-label {
  font-size: 14px;
  font-weight: 500;
  color: #0f172a;
}
.setting-row-desc {
  margin-top: 2px;
  font-size: 12.5px;
  color: #64748b;
}
.setting-row-control {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}
</style>
