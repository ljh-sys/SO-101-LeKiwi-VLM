<template>
  <div class="base-settings-wrap">
    <header class="section-header">
      <div class="section-title-group">
        <h1 class="section-title">底盘配置</h1>
      </div>
      <div class="section-actions">
        <a-button :loading="loading" @click="loadConfig">重置</a-button>
        <a-button type="primary" :loading="saving" @click="onSave">保存配置</a-button>
      </div>
    </header>

    <div v-if="cfg" class="setting-list">
      <div class="setting-group-label">轮毂舵机 ID 与极性（严禁占用机械臂 1~6）</div>

      <div class="setting-row">
        <div class="setting-row-info">
          <div class="setting-row-label">左前轮</div>
          <div class="setting-row-desc">LeKiwi 默认 ID 7（安装角 240°）</div>
        </div>
        <div class="setting-row-control">
          <a-input-number v-model:value="cfg.wheels.left_id" :min="7" :max="253" style="width: 88px" />
          <a-switch v-model:checked="cfg.wheels.left_invert" checked-children="反向" un-checked-children="正向" />
        </div>
      </div>

      <div class="setting-row">
        <div class="setting-row-info">
          <div class="setting-row-label">后轮</div>
          <div class="setting-row-desc">LeKiwi 默认 ID 8（安装角 0°）</div>
        </div>
        <div class="setting-row-control">
          <a-input-number v-model:value="cfg.wheels.back_id" :min="7" :max="253" style="width: 88px" />
          <a-switch v-model:checked="cfg.wheels.back_invert" checked-children="反向" un-checked-children="正向" />
        </div>
      </div>

      <div class="setting-row">
        <div class="setting-row-info">
          <div class="setting-row-label">右前轮</div>
          <div class="setting-row-desc">LeKiwi 默认 ID 9（安装角 120°）</div>
        </div>
        <div class="setting-row-control">
          <a-input-number v-model:value="cfg.wheels.right_id" :min="7" :max="253" style="width: 88px" />
          <a-switch v-model:checked="cfg.wheels.right_invert" checked-children="反向" un-checked-children="正向" />
        </div>
      </div>

      <div class="setting-group-label">安全限幅与运动学参数</div>

      <div class="setting-row">
        <div class="setting-row-info">
          <div class="setting-row-label">最大线速度 / 角速度</div>
          <div class="setting-row-desc">单位 m/s 与 rad/s</div>
        </div>
        <div class="setting-row-control">
          <a-input-number v-model:value="cfg.safety.max_linear_vel" :min="0.05" :max="1.5" :step="0.05" style="width: 96px" />
          <a-input-number v-model:value="cfg.safety.max_angular_vel" :min="0.2" :max="6.0" :step="0.2" style="width: 96px" />
        </div>
      </div>

      <div class="setting-row">
        <div class="setting-row-info">
          <div class="setting-row-label">单轮最大转速 / 加速度</div>
          <div class="setting-row-desc">STS3215 steps/s 与硬件加速度寄存器</div>
        </div>
        <div class="setting-row-control">
          <a-input-number v-model:value="cfg.safety.max_raw_speed" :min="300" :max="4000" :step="100" style="width: 104px" />
          <a-input-number v-model:value="cfg.safety.acceleration" :min="0" :max="254" :step="5" style="width: 88px" />
        </div>
      </div>

      <div class="setting-row">
        <div class="setting-row-info">
          <div class="setting-row-label">松手看门狗超时</div>
          <div class="setting-row-desc">超过设定毫秒未收到新指令自动刹停（默认 350ms）</div>
        </div>
        <div class="setting-row-control">
          <a-input-number v-model:value="cfg.safety.watchdog_timeout_ms" :min="120" :max="2000" :step="50" addon-after="ms" style="width: 132px" />
        </div>
      </div>

      <div class="setting-row">
        <div class="setting-row-info">
          <div class="setting-row-label">轮径 / 轮心半径</div>
          <div class="setting-row-desc">LeKiwi 标准全向轮 0.05m / 底盘半径 0.125m</div>
        </div>
        <div class="setting-row-control">
          <a-input-number v-model:value="cfg.kinematics.wheel_radius_m" :min="0.02" :max="0.2" :step="0.005" style="width: 96px" />
          <a-input-number v-model:value="cfg.kinematics.base_radius_m" :min="0.05" :max="0.5" :step="0.005" style="width: 96px" />
        </div>
      </div>

      <div class="setting-group-label">底盘前置 RGB 相机</div>

      <div class="setting-row">
        <div class="setting-row-info">
          <div class="setting-row-label">相机设备</div>
          <div class="setting-row-desc">留空自动匹配 {{ cfg.camera.name_hint || 'JYU2C-2083' }}</div>
        </div>
        <div class="setting-row-control">
          <a-select
            v-model:value="cfg.camera.device"
            :options="camOptions"
            allow-clear
            placeholder="自动匹配 RGB 相机"
            style="width: 240px"
          />
          <a-button @click="onResetWb">重置白平衡</a-button>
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
            :options="[
              { label: '0°（正装）', value: 0 },
              { label: '90°', value: 90 },
              { label: '180°（倒装）', value: 180 },
              { label: '270°', value: 270 },
            ]"
            style="width: 140px"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  App as AntApp,
  Button as AButton,
  InputNumber as AInputNumber,
  Select as ASelect,
  Switch as ASwitch,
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

const { message } = AntApp.useApp()
const cfg = ref<BaseConfig | null>(null)
const camInfo = ref<BaseCameraInfo | null>(null)
const loading = ref(false)
const saving = ref(false)

const camOptions = computed(() => {
  const list = camInfo.value?.cameras || []
  return [
    { label: '自动匹配 RGB 相机', value: '' },
    ...list.map((c) => ({ label: `${c.device} · ${c.name}`, value: c.device })),
  ]
})

async function loadConfig(): Promise<void> {
  loading.value = true
  try {
    const [c, cam] = await Promise.all([fetchBaseConfig(), fetchBaseCameraInfo()])
    cfg.value = c
    camInfo.value = cam
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    loading.value = false
  }
}

async function onSave(): Promise<void> {
  if (!cfg.value) return
  const ids = [cfg.value.wheels.left_id, cfg.value.wheels.back_id, cfg.value.wheels.right_id]
  if (new Set(ids).size !== 3) {
    message.warning('三个轮毂舵机 ID 不能重复')
    return
  }
  saving.value = true
  try {
    cfg.value = await saveBaseConfig(cfg.value)
    message.success('底盘配置已保存')
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    saving.value = false
  }
}

async function onResetWb(): Promise<void> {
  try {
    const res = await resetBaseCameraWb(cfg.value?.camera.device || camInfo.value?.device)
    message.success(res.ok ? `已恢复 ${res.device} 自动白平衡` : '未检测到可调白平衡参数')
  } catch (err) {
    message.error(errorMessage(err))
  }
}

onMounted(() => {
  void loadConfig()
})
</script>

<style scoped>
.base-settings-wrap {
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
.setting-list {
  display: flex;
  flex-direction: column;
}
.setting-group-label {
  margin-top: 16px;
  margin-bottom: 4px;
  font-size: 12px;
  font-weight: 600;
  color: #64748b;
  letter-spacing: 0.02em;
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
