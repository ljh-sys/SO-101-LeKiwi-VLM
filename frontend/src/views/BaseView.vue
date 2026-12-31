<template>
  <main
    ref="cockpitRef"
    class="cockpit"
    :class="{
      'is-fullscreen': isFullscreen,
      'portrait-landscape': portraitForcedLandscape,
    }"
  >
    <!-- 主视口：全画幅沉浸 FPV 画面 + 悬浮交互层 -->
    <section class="fpv-stage" :class="{ paused: !cameraOn }">
      <img
        v-if="cameraOn && streamUrl && !camError"
        :key="camNonce"
        :src="streamUrl"
        alt="底盘前置 RGB 视角"
        class="fpv-img"
        :class="{ cover: camFill }"
        :style="imgTransformStyle"
        decoding="async"
        draggable="false"
        @load="onCamLoad"
        @error="onCamError"
      />
      <div v-else class="fpv-standby">
        <div class="standby-core">
          <div class="standby-orb" :class="{ paused: !cameraOn }">
            <svg v-if="!cameraOn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
              <rect x="6.5" y="5" width="4" height="14" rx="1.2" />
              <rect x="13.5" y="5" width="4" height="14" rx="1.2" />
            </svg>
            <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
              <path d="M10.5 6H15l1.5 2H19a2 2 0 0 1 2 2v7.5" />
              <path d="M18.5 19H5a2 2 0 0 1-2-2V10a2 2 0 0 1 2-2h2.2" />
              <path d="M3 3l18 18" />
            </svg>
          </div>
          <div class="standby-title">{{ standbyTitle }}</div>
          <div class="standby-desc">{{ standbyDesc }}</div>
          <div class="standby-actions">
            <button v-if="!cameraOn" type="button" class="standby-btn primary" @click="toggleCamera">
              恢复画面
            </button>
            <button v-else type="button" class="standby-btn primary" :disabled="camProbing" @click="retryCamera">
              {{ camProbing ? '探测中...' : '重新连接' }}
            </button>
            <button v-if="cameraOn" type="button" class="standby-btn ghost" @click="openBaseCameraSettings">
              相机设置
            </button>
          </div>
        </div>
      </div>

      <div class="fpv-vignette" aria-hidden="true" />

      <!-- 移动端专属：极淡中心光学准星（DJI Fly 风格） -->
      <svg class="dji-reticle" viewBox="0 0 64 64" fill="none" aria-hidden="true">
        <path d="M22 32h7M35 32h7M32 22v7M32 35v7" stroke="rgba(255,255,255,0.42)" stroke-width="1" stroke-linecap="round" />
        <circle cx="32" cy="32" r="1.4" fill="rgba(255,255,255,0.55)" />
      </svg>

      <!-- 桌面端顶部悬浮控制台：左相机胶囊 · 中异常告警 · 右硬件遥测与调试入口 -->
      <div class="hud-top desktop-hud-top">
        <div class="hud-pill cam-pill">
          <i class="live-dot" :class="{ on: cameraOn && camLive }" />
          <span>RGB</span>
          <span class="hud-sep" />
          <button
            type="button"
            class="hud-icon-btn"
            :title="cameraOn ? '暂停画面' : '恢复画面'"
            :aria-label="cameraOn ? '暂停画面' : '恢复画面'"
            @click="toggleCamera"
          >
            <svg v-if="cameraOn" viewBox="0 0 16 16" fill="currentColor"><rect x="3.5" y="3" width="3" height="10" rx="1" /><rect x="9.5" y="3" width="3" height="10" rx="1" /></svg>
            <svg v-else viewBox="0 0 16 16" fill="currentColor"><path d="M4.5 3.2 13 8l-8.5 4.8V3.2Z" /></svg>
          </button>
          <button
            v-if="cameraOn"
            type="button"
            class="hud-icon-btn"
            title="重连画面"
            aria-label="重连画面"
            @click="reloadCamera"
          >
            <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
              <path d="M13 8a5 5 0 1 1-1.3-3.4M13 3v2.5h-2.5" />
            </svg>
          </button>
          <button
            type="button"
            class="hud-icon-btn"
            title="重置自动白平衡"
            aria-label="重置自动白平衡"
            @click="onResetWb"
          >
            <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round">
              <circle cx="8" cy="8" r="2.6" />
              <path d="M8 2.2v1.5M8 12.3v1.5M2.2 8h1.5M12.3 8h1.5M3.9 3.9l1.1 1.1M11 11l1.1 1.1M12.1 3.9 11 5M5 11l-1.1 1.1" />
            </svg>
          </button>
          <button
            type="button"
            class="hud-icon-btn"
            :class="{ active: camRotate !== 0 }"
            :title="`旋转画面 (当前 ${camRotate}°)`"
            aria-label="旋转画面"
            @click="onFlipRotate"
          >
            <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M12.5 5.5A5 5 0 0 0 3.8 4.8M3.5 10.5a5 5 0 0 0 8.7.7M3.5 2.6v2.6h2.6M12.5 13.4v-2.6H9.9" />
            </svg>
          </button>
          <button
            type="button"
            class="hud-icon-btn"
            :class="{ active: isFullscreen }"
            :title="isFullscreen ? '退出全屏' : '进入全屏'"
            :aria-label="isFullscreen ? '退出全屏' : '进入全屏'"
            @click="toggleFullscreen"
          >
            <svg v-if="!isFullscreen" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M2.5 6V2.5H6M10 2.5h3.5V6M13.5 10v3.5H10M6 13.5H2.5V10" />
            </svg>
            <svg v-else viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M6 2.5V6H2.5M13.5 6H10V2.5M10 13.5V10h3.5M2.5 10H6v3.5" />
            </svg>
          </button>
        </div>

        <div class="hud-top-center">
          <div v-if="status.estop" class="hud-alert danger">
            <span>急停锁定</span>
            <button type="button" class="hud-inline-action" @click="onClearEstop">解除</button>
          </div>
          <div v-else-if="!status.connected" class="hud-alert warn">
            <span>串口未连接</span>
            <button type="button" class="hud-inline-action" :disabled="connecting" @click="onQuickConnect">
              {{ connecting ? '连接中' : '连接' }}
            </button>
          </div>
          <div v-else-if="status.watchdog_triggered" class="hud-alert info">
            已刹停
          </div>
          <div v-if="gamepadName" class="hud-pill gp-pill">
            <i class="live-dot on" />
            <span>手柄</span>
          </div>
        </div>

        <!-- 桌面端右上角：紧凑型三轮遥测胶囊 + 释力 + 调试抽屉开关 -->
        <div class="hud-pill desktop-hw-dock">
          <span class="hw-metric" :class="hwHealthClass" title="总线最低电压与最高温度">
            <svg class="hw-batt-icon" viewBox="0 0 18 12" fill="none" aria-hidden="true">
              <rect x="0.8" y="1.2" width="14" height="9.6" rx="2" stroke="currentColor" stroke-width="1.3" />
              <rect x="2.6" y="3" :width="batteryBarWidth" height="6" rx="0.8" fill="currentColor" />
              <path d="M16.5 4.2v3.6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
            </svg>
            <b>{{ busVoltageText }}</b>
            <em v-if="maxWheelTempText">{{ maxWheelTempText }}</em>
          </span>

          <span class="hud-sep" />

          <div class="hw-wheels" aria-label="三轮实时转速">
            <span
              v-for="w in status.wheels"
              :key="w.id"
              class="hw-wheel-chip"
              :class="{ active: Math.abs(w.present_speed) > 15 }"
              :title="`${w.name} #${w.id} · 负载 ${Math.abs(w.load_percent).toFixed(0)}% · ${w.temperature_c ?? '--'}°C`"
            >
              <i class="w-micro-dot" :class="{ on: w.online }" />
              <em>#{{ w.id }}</em>
              <b>{{ w.present_speed }}</b>
            </span>
          </div>

          <span class="hud-sep" />

          <button
            v-if="status.connected"
            type="button"
            class="hw-pill-btn"
            :class="{ warn: !status.torque_enabled }"
            :title="status.torque_enabled ? '释放三轮力矩' : '恢复三轮力矩'"
            @click="onToggleTorque"
          >
            {{ status.torque_enabled ? '释力' : '上力' }}
          </button>

          <button
            type="button"
            class="hw-pill-btn"
            :class="{ active: mobileRailOpen }"
            title="打开轮毂遥测与总线调试抽屉"
            @click="openDesktopInspector"
          >
            <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M2.5 4.5h11M2.5 8h11M2.5 11.5h11" />
              <circle cx="5.5" cy="4.5" r="1.4" fill="currentColor" stroke="none" />
              <circle cx="10.5" cy="8" r="1.4" fill="currentColor" stroke="none" />
              <circle cx="6.5" cy="11.5" r="1.4" fill="currentColor" stroke="none" />
            </svg>
            <span>调试</span>
          </button>
        </div>
      </div>

      <!-- 移动端专属：DJI 全屏横屏无框顶部遥测条 -->
      <div class="dji-top-bar">
        <div class="dji-top-left">
          <button
            type="button"
            class="dji-ghost-icon"
            title="返回主页"
            aria-label="返回主页"
            @click="onExitToHome"
          >
            <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
              <path d="M10 3.2 5.2 8 10 12.8" />
            </svg>
          </button>
          <span class="dji-status-badge" :class="djiStatusClass">
            <i class="live-dot" :class="{ on: status.connected && !status.estop }" />
            <span>{{ djiStatusLabel }}</span>
          </span>
          <button
            v-if="status.estop"
            type="button"
            class="dji-chip-btn warn"
            @click="onClearEstop"
          >
            解除急停
          </button>
          <button
            v-else-if="!status.connected"
            type="button"
            class="dji-chip-btn warn"
            :disabled="connecting"
            @click="onQuickConnect"
          >
            {{ connecting ? '连接中' : '连接' }}
          </button>
        </div>

        <div class="dji-telemetry-inline" aria-label="实时速度">
          <span><em>Vx</em><b>{{ fmtVel(displayVx) }}</b></span>
          <i class="dji-dot-sep" />
          <span><em>Vy</em><b>{{ fmtVel(displayVy) }}</b></span>
          <i class="dji-dot-sep" />
          <span><em>ω</em><b>{{ fmtVel(displayOmega) }}</b></span>
        </div>

        <div class="dji-top-right">
          <button
            v-if="!status.estop"
            type="button"
            class="dji-estop-chip"
            aria-label="急停"
            @click="onMobileEstop"
          >
            急停
          </button>
          <button
            type="button"
            class="dji-ghost-icon"
            :class="{ active: camRotate !== 0 }"
            aria-label="瞬时翻转画面"
            @click="onFlipRotate"
          >
            <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M12.5 5.5A5 5 0 0 0 3.8 4.8M3.5 10.5a5 5 0 0 0 8.7.7M3.5 2.6v2.6h2.6M12.5 13.4v-2.6H9.9" />
            </svg>
          </button>
          <button
            type="button"
            class="dji-ghost-icon"
            :class="{ active: isFullscreen }"
            :aria-label="isFullscreen ? '退出全屏' : '进入全屏'"
            @click="toggleFullscreen"
          >
            <svg v-if="!isFullscreen" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M2.5 6V2.5H6M10 2.5h3.5V6M13.5 10v3.5H10M6 13.5H2.5V10" />
            </svg>
            <svg v-else viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
              <path d="M6 2.5V6H2.5M13.5 6H10V2.5M10 13.5V10h3.5M2.5 10H6v3.5" />
            </svg>
          </button>
          <button
            type="button"
            class="dji-volt-trigger"
            aria-label="展开轮毂与控制面板"
            @click="mobileRailOpen = true"
          >
            <svg class="dji-batt-icon" viewBox="0 0 18 12" fill="none" aria-hidden="true">
              <rect x="0.8" y="1.2" width="14" height="9.6" rx="2" stroke="currentColor" stroke-width="1.3" />
              <rect x="2.6" y="3" :width="batteryBarWidth" height="6" rx="0.8" fill="currentColor" />
              <path d="M16.5 4.2v3.6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" />
            </svg>
            <span>{{ busVoltageText }}</span>
            <svg class="dji-more-icon" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
              <circle cx="3.5" cy="8" r="1.3" />
              <circle cx="8" cy="8" r="1.3" />
              <circle cx="12.5" cy="8" r="1.3" />
            </svg>
          </button>
        </div>
      </div>

      <!-- 左上角腕部视角画中画（PC 端与移动端横屏共用自适应定位） -->
      <div
        v-if="!wristCollapsed"
        class="wrist-pip"
        :class="{ expanded: wristExpanded, offline: !wristStreamUrl || wristError }"
        @pointerdown.stop
      >
        <img
          v-if="wristStreamUrl && !wristError"
          :key="wristNonce"
          :src="wristStreamUrl"
          alt="腕部相机视角"
          class="wrist-pip-img"
          decoding="async"
          draggable="false"
          @load="onWristLoad"
          @error="onWristError"
          @dblclick="wristExpanded = !wristExpanded"
        />
        <div v-else class="wrist-pip-empty">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M10.5 6H15l1.5 2H19a2 2 0 0 1 2 2v7.5" />
            <path d="M18.5 19H5a2 2 0 0 1-2-2V10a2 2 0 0 1 2-2h2.2" />
            <path d="M3 3l18 18" />
          </svg>
          <span>{{ wristDevice ? '腕部信号中断' : '腕部未配置' }}</span>
          <div class="wrist-pip-empty-actions">
            <button type="button" class="wp-chip" @click="reconnectWrist">重试</button>
            <button type="button" class="wp-chip ghost" @click="openWristCameraSettings">设置</button>
          </div>
        </div>

        <div class="wrist-pip-bar">
          <span class="wp-tag">
            <i class="live-dot" :class="{ on: wristLive && !wristError }" />
            <span>腕部</span>
          </span>
          <div class="wp-actions">
            <button
              type="button"
              class="wp-btn"
              :title="wristExpanded ? '还原尺寸' : '放大画面'"
              :aria-label="wristExpanded ? '还原尺寸' : '放大画面'"
              @click="wristExpanded = !wristExpanded"
            >
              <svg v-if="!wristExpanded" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <path d="M9.5 2.5h4v4M13.5 2.5 9 7M6.5 13.5h-4v-4M2.5 13.5 7 9" />
              </svg>
              <svg v-else viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <path d="M9.5 6.5h4M9.5 6.5v-4M13.5 2.5 9.5 6.5M6.5 9.5h-4M6.5 9.5v4M2.5 13.5 6.5 9.5" />
              </svg>
            </button>
            <button
              type="button"
              class="wp-btn"
              title="重连腕部画面"
              aria-label="重连腕部画面"
              @click="reconnectWrist"
            >
              <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
                <path d="M13 8a5 5 0 1 1-1.3-3.4" />
                <path d="M13 3v2.6h-2.6" />
              </svg>
            </button>
            <button
              type="button"
              class="wp-btn"
              title="收起腕部画面"
              aria-label="收起腕部画面"
              @click="wristCollapsed = true"
            >
              <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round">
                <path d="M3.5 8h9" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      <button
        v-else
        type="button"
        class="wrist-pip-pill"
        title="展开腕部视角"
        aria-label="展开腕部视角"
        @pointerdown.stop
        @click="expandWristPip"
      >
        <i class="live-dot" :class="{ on: Boolean(wristDevice) }" />
        <span>腕部</span>
      </button>

      <!-- 移动端右上角：机械臂智能体悬浮球 + 极简指令浮窗 -->
      <button
        type="button"
        class="dji-agent-fab"
        :class="{ open: agentPanelOpen, running: agentRunning }"
        :aria-label="agentPanelOpen ? '收起机械臂指令' : '打开机械臂指令'"
        @click="toggleAgentPanel"
      >
        <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">
          <path d="M10 2.8v2M5 7.2h10a1.8 1.8 0 0 1 1.8 1.8v4.2A1.8 1.8 0 0 1 15 15H5a1.8 1.8 0 0 1-1.8-1.8V9A1.8 1.8 0 0 1 5 7.2Z" />
          <circle cx="7.6" cy="11.1" r="0.9" fill="currentColor" stroke="none" />
          <circle cx="12.4" cy="11.1" r="0.9" fill="currentColor" stroke="none" />
        </svg>
        <span v-if="agentRunning" class="fab-step-badge">{{ agentStepCount }}</span>
      </button>

      <div v-if="agentPanelOpen" class="dji-agent-panel" @pointerdown.stop>
        <div class="dap-head">
          <span class="dap-title">
            <i class="live-dot" :class="{ on: agentRunning }" />
            <span>{{ agentHeaderText }}</span>
          </span>
          <div class="dap-head-btns">
            <button
              type="button"
              class="dap-mini-btn"
              :disabled="agentRunning || agentResetting"
              @click="onAgentReset"
            >
              {{ agentResetting ? '归位中' : '归位' }}
            </button>
            <button type="button" class="dap-close-btn" aria-label="关闭" @click="agentPanelOpen = false">✕</button>
          </div>
        </div>

        <form class="dap-form" @submit.prevent="onAgentSubmit">
          <input
            ref="agentInputRef"
            v-model="agentInstruction"
            type="text"
            class="dap-input"
            placeholder="输入指令让机械臂动作..."
            maxlength="300"
            :disabled="agentRunning || agentSubmitting"
          />
          <button
            v-if="agentRunning"
            type="button"
            class="dap-action-btn danger"
            :disabled="agentStopping"
            @click="onAgentStop"
          >
            {{ agentStopping ? '停止中' : '停止' }}
          </button>
          <button
            v-else
            type="submit"
            class="dap-action-btn primary"
            :disabled="agentSubmitting || !agentInstruction.trim()"
          >
            {{ agentSubmitting ? '启动' : '执行' }}
          </button>
        </form>

        <div v-if="agentFeedbackText" class="dap-feedback" :class="agentFeedbackClass">
          {{ agentFeedbackText }}
        </div>
      </div>

      <!-- 底部悬浮交互层：桌面端无摇杆（左下速度档位 + 右下QWE/ASD）；移动端纯方向箭头（左4向移动 + 右2向视角转向） -->
      <div class="hud-bottom">
        <!-- 桌面端底部居中：一体化高质感悬浮操控坞（速度 + 档位 + QWE/ASD 键盘键位，无原生滑条） -->
        <div class="desktop-command-dock">
          <div class="dock-vel-group">
            <div class="hv-item">
              <small>Vx</small>
              <b>{{ fmtVel(displayVx) }}</b>
            </div>
            <span class="hv-sep" />
            <div class="hv-item">
              <small>Vy</small>
              <b>{{ fmtVel(displayVy) }}</b>
            </div>
            <span class="hv-sep" />
            <div class="hv-item">
              <small>ω</small>
              <b>{{ fmtVel(displayOmega) }}</b>
            </div>
          </div>

          <span class="dock-divider" />

          <div class="hud-gears" role="group" aria-label="速度档位">
            <button
              v-for="g in GEARS"
              :key="g.id"
              type="button"
              class="gear-btn"
              :class="{ active: gearId === g.id }"
              @click="gearId = g.id"
            >
              {{ g.label }}
            </button>
          </div>

          <span class="dock-divider" />

          <div class="dock-keys-cluster" role="group" aria-label="键盘与点按操控">
            <button
              type="button"
              class="keycap"
              :class="{ on: pressedKeys.has('KeyQ') || rotHold === 1 }"
              title="左转 (Q)"
              @pointerdown.prevent="onRotHoldDown(1, $event)"
              @pointerup="onRotHoldUp($event)"
              @pointercancel="onRotHoldUp($event)"
            >
              <b>Q</b><i>↶</i>
            </button>
            <button
              type="button"
              class="keycap"
              :class="{ on: pressedKeys.has('KeyW') || padHold === 'w' }"
              title="前进 (W)"
              @pointerdown.prevent="onPadHoldDown('w', $event)"
              @pointerup="onPadHoldUp($event)"
              @pointercancel="onPadHoldUp($event)"
            >
              <b>W</b><i>↑</i>
            </button>
            <button
              type="button"
              class="keycap"
              :class="{ on: pressedKeys.has('KeyE') || rotHold === -1 }"
              title="右转 (E)"
              @pointerdown.prevent="onRotHoldDown(-1, $event)"
              @pointerup="onRotHoldUp($event)"
              @pointercancel="onRotHoldUp($event)"
            >
              <b>E</b><i>↷</i>
            </button>
            <button
              type="button"
              class="keycap"
              :class="{ on: pressedKeys.has('KeyA') || padHold === 'a' }"
              title="左移 (A)"
              @pointerdown.prevent="onPadHoldDown('a', $event)"
              @pointerup="onPadHoldUp($event)"
              @pointercancel="onPadHoldUp($event)"
            >
              <b>A</b><i>←</i>
            </button>
            <button
              type="button"
              class="keycap"
              :class="{ on: pressedKeys.has('KeyS') || padHold === 's' }"
              title="后退 (S)"
              @pointerdown.prevent="onPadHoldDown('s', $event)"
              @pointerup="onPadHoldUp($event)"
              @pointercancel="onPadHoldUp($event)"
            >
              <b>S</b><i>↓</i>
            </button>
            <button
              type="button"
              class="keycap"
              :class="{ on: pressedKeys.has('KeyD') || padHold === 'd' }"
              title="右移 (D)"
              @pointerdown.prevent="onPadHoldDown('d', $event)"
              @pointerup="onPadHoldUp($event)"
              @pointercancel="onPadHoldUp($event)"
            >
              <b>D</b><i>→</i>
            </button>
          </div>
        </div>

        <!-- 移动端左下：前后左右 4 个方向箭头按键（十字 D-Pad，支持多指按住） -->
        <div class="dji-dpad" role="group" aria-label="移动方向控制">
          <button
            type="button"
            class="dji-arrow-btn pos-up"
            :class="{ on: padHold === 'w' }"
            aria-label="前进"
            @pointerdown.prevent="onPadHoldDown('w', $event)"
            @pointerup="onPadHoldUp($event)"
            @pointercancel="onPadHoldUp($event)"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M12 18V6M6.5 11.5 12 6l5.5 5.5" />
            </svg>
          </button>
          <button
            type="button"
            class="dji-arrow-btn pos-left"
            :class="{ on: padHold === 'a' }"
            aria-label="左移"
            @pointerdown.prevent="onPadHoldDown('a', $event)"
            @pointerup="onPadHoldUp($event)"
            @pointercancel="onPadHoldUp($event)"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M18 12H6M11.5 6.5 6 12l5.5 5.5" />
            </svg>
          </button>
          <span class="dji-dpad-center" aria-hidden="true" />
          <button
            type="button"
            class="dji-arrow-btn pos-right"
            :class="{ on: padHold === 'd' }"
            aria-label="右移"
            @pointerdown.prevent="onPadHoldDown('d', $event)"
            @pointerup="onPadHoldUp($event)"
            @pointercancel="onPadHoldUp($event)"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M6 12h12M12.5 6.5 18 12l-5.5 5.5" />
            </svg>
          </button>
          <button
            type="button"
            class="dji-arrow-btn pos-down"
            :class="{ on: padHold === 's' }"
            aria-label="后退"
            @pointerdown.prevent="onPadHoldDown('s', $event)"
            @pointerup="onPadHoldUp($event)"
            @pointercancel="onPadHoldUp($event)"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M12 6v12M6.5 12.5 12 18l5.5-5.5" />
            </svg>
          </button>
        </div>

        <!-- 移动端底部正中：DJI 式极简档位拨片（慢 / 中 / 快） -->
        <div class="dji-bottom-center">
          <div class="dji-mode-switch" role="group" aria-label="速度档位">
            <button
              v-for="g in GEARS"
              :key="g.id"
              type="button"
              class="dji-mode-btn"
              :class="{ active: gearId === g.id }"
              @click="gearId = g.id"
            >
              {{ g.label }}
            </button>
          </div>
        </div>

        <!-- 移动端右下：左右调整视角（方向）箭头按键（独立 pointerId，支持边走边转） -->
        <div class="dji-turn-pad" role="group" aria-label="左右视角转向">
          <button
            type="button"
            class="dji-turn-btn"
            :class="{ on: rotHold === 1 }"
            aria-label="左转视角"
            @pointerdown.prevent="onRotHoldDown(1, $event)"
            @pointerup="onRotHoldUp($event)"
            @pointercancel="onRotHoldUp($event)"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
              <path d="M9 7 4 12l5 5" />
              <path d="M4.5 12H14a6 6 0 0 1 6 6" />
            </svg>
          </button>
          <button
            type="button"
            class="dji-turn-btn"
            :class="{ on: rotHold === -1 }"
            aria-label="右转视角"
            @pointerdown.prevent="onRotHoldDown(-1, $event)"
            @pointerup="onRotHoldUp($event)"
            @pointercancel="onRotHoldUp($event)"
          >
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
              <path d="m15 7 5 5-5 5" />
              <path d="M19.5 12H10a6 6 0 0 0-6 6" />
            </svg>
          </button>
        </div>
      </div>
    </section>

    <!-- 移动端抽屉遮罩（置于 cockpit 内部，随 90° 横屏旋转自然对齐） -->
    <div v-if="mobileRailOpen" class="rail-backdrop" @click="mobileRailOpen = false" />

    <!-- 右侧：精简细线侧栏（桌面常驻 248px，移动端滑出抽屉） -->
    <aside class="telemetry-rail" :class="{ open: mobileRailOpen }">
      <div class="rail-mode-bar">
        <div class="mode-seg" role="tablist">
          <button type="button" class="seg-btn" :class="{ active: railMode === 'drive' }" @click="railMode = 'drive'">轮毂</button>
          <button type="button" class="seg-btn" :class="{ active: railMode === 'debug' }" @click="railMode = 'debug'">调试</button>
        </div>
        <div class="rail-head-actions">
          <button
            v-if="status.connected"
            type="button"
            class="torque-mini-btn"
            :class="{ off: !status.torque_enabled }"
            :title="status.torque_enabled ? '释放三轮力矩' : '恢复三轮力矩'"
            @click="onToggleTorque"
          >
            {{ status.torque_enabled ? '释力' : '上力' }}
          </button>
          <button
            type="button"
            class="rail-close-btn"
            aria-label="关闭侧栏"
            @click="mobileRailOpen = false"
          >
            ✕
          </button>
        </div>
      </div>

      <!-- 移动端抽屉内快捷画面控制 -->
      <div class="rail-block mobile-cam-tools">
        <div class="block-head">
          <span class="block-title">画面控制</span>
        </div>
        <div class="mobile-cam-grid">
          <button type="button" class="mini-action-btn" @click="toggleCamera">{{ cameraOn ? '暂停' : '恢复' }}</button>
          <button type="button" class="mini-action-btn" @click="reloadCamera">重连</button>
          <button type="button" class="mini-action-btn" @click="onResetWb">白平衡</button>
          <button type="button" class="mini-action-btn" @click="camFill = !camFill">{{ camFill ? '适配' : '铺满' }}</button>
        </div>
      </div>

      <!-- 轮毂遥测 -->
      <template v-if="railMode === 'drive'">
        <div class="rail-block">
          <div class="block-head">
            <span class="state-chip" :class="driveBadgeClass">{{ driveBadgeText }}</span>
            <span class="volt-tag">{{ busVoltageText }}</span>
          </div>
          <div class="wheel-list">
            <div v-for="w in status.wheels" :key="w.id" class="wheel-row">
              <div class="wr-top">
                <span class="wr-name">
                  <i class="w-dot" :class="{ on: w.online }" />
                  {{ w.name }}
                  <em>#{{ w.id }}</em>
                </span>
                <span class="wr-spd">{{ w.present_speed }}</span>
              </div>
              <div class="wr-bar">
                <div class="wr-fill" :style="wheelBarStyle(w.present_speed)" />
              </div>
              <div class="wr-meta">
                <span>{{ Math.abs(w.load_percent).toFixed(0) }}%</span>
                <span>{{ w.temperature_c !== null ? `${w.temperature_c}°C` : '--' }}</span>
              </div>
            </div>
          </div>
        </div>
      </template>

      <!-- 硬件调试 -->
      <template v-else>
        <div class="rail-block">
          <div class="block-head">
            <span class="block-title">总线扫描</span>
            <button type="button" class="mini-action-btn" :disabled="!status.connected || scanning" @click="onScanBus">
              {{ scanning ? '扫描中' : '扫描' }}
            </button>
          </div>
          <div v-if="scanRows.length" class="scan-list">
            <div v-for="row in scanRows" :key="row.id" class="scan-row">
              <span class="scan-id">#{{ row.id }}</span>
              <span class="scan-role" :class="row.role">{{ row.role === 'arm' ? '臂' : row.role === 'wheel' ? '轮' : '其他' }}</span>
              <span class="scan-mode">{{ row.operating_mode === 1 ? '速度' : row.operating_mode === 0 ? '位置' : '--' }}</span>
              <span class="scan-volt">{{ row.voltage_v ? `${row.voltage_v.toFixed(1)}V` : '--' }}</span>
            </div>
          </div>
        </div>

        <div class="rail-block">
          <button
            type="button"
            class="full-action-btn"
            :disabled="!status.connected || initingWheels"
            @click="onInitWheels"
          >
            {{ initingWheels ? '写入中...' : '初始化三轮速度模式' }}
          </button>
        </div>

        <div class="rail-block">
          <div class="block-head">
            <span class="block-title">单轮测试</span>
          </div>
          <div class="test-wheel-list">
            <div v-for="w in status.wheels" :key="w.id" class="tw-row">
              <span class="tw-label">{{ w.name }} #{{ w.id }}</span>
              <div class="tw-btns">
                <button type="button" class="mini-action-btn" :disabled="!canDrive || testingId === w.id" @click="onTestWheel(w.id, -600)">反</button>
                <button type="button" class="mini-action-btn" :disabled="!canDrive || testingId === w.id" @click="onTestWheel(w.id, 600)">正</button>
              </div>
            </div>
          </div>
        </div>

        <div class="rail-block">
          <div class="block-head">
            <span class="block-title">单电机改 ID</span>
          </div>
          <div class="assign-row">
            <select v-model.number="assignTargetId" class="assign-select" aria-label="目标轮毂ID">
              <option :value="7">左轮 #7</option>
              <option :value="8">后轮 #8</option>
              <option :value="9">右轮 #9</option>
            </select>
            <button
              type="button"
              class="mini-action-btn danger"
              :disabled="!status.connected || assigningId"
              @click="onAssignId"
            >
              {{ assigningId ? '写入中' : '写入' }}
            </button>
          </div>
        </div>
      </template>
    </aside>
  </main>
</template>

<script setup lang="ts">
import { computed, onActivated, onDeactivated, onMounted, onUnmounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { App as AntApp } from 'ant-design-vue'
import { api, errorMessage } from '../api'
import type { AgentRunStatusResponse, SettingsResponse } from '../types'
import {
  assignBaseMotorId,
  clearBaseEstop,
  connectBaseSerial,
  fetchBaseCameraInfo,
  initBaseWheels,
  resetBaseCameraWb,
  scanBaseBus,
  sendBaseStop,
  sendBaseVelocity,
  setBaseTorque,
  testBaseWheel,
  triggerBaseEstop,
  useBaseControl,
  type BusScanRow,
} from '../composables/useBaseControl'

const ROTATE_STORAGE_KEY = 'lekiwi_base_cam_rotate'

const router = useRouter()
const { message } = AntApp.useApp()
const { status, connecting, retainBaseSocket, releaseBaseSocket } = useBaseControl()

const cockpitRef = ref<HTMLElement | null>(null)
const railMode = ref<'drive' | 'debug'>('drive')
const mobileRailOpen = ref(false)
const viewActive = ref(false)

// 视口与横屏/全屏状态
const vpWidth = ref(typeof window !== 'undefined' ? window.innerWidth : 1440)
const vpHeight = ref(typeof window !== 'undefined' ? window.innerHeight : 900)
const isFullscreen = ref(false)

const isMobileLayout = computed(() => Math.min(vpWidth.value, vpHeight.value) <= 680 || vpWidth.value <= 960)
const portraitForcedLandscape = computed(() => isMobileLayout.value && vpHeight.value > vpWidth.value)

function syncViewport(): void {
  vpWidth.value = window.innerWidth
  vpHeight.value = window.innerHeight
}

function getFullscreenElement(): Element | null {
  const doc = document as Document & { webkitFullscreenElement?: Element | null }
  return document.fullscreenElement || doc.webkitFullscreenElement || null
}

function syncFullscreenState(): void {
  const nativeFs = Boolean(getFullscreenElement())
  if (!nativeFs && isFullscreen.value) {
    isFullscreen.value = false
    document.documentElement.classList.remove('fpv-fullscreen')
    try {
      const ori = screen.orientation as ScreenOrientation & { unlock?: () => void }
      ori?.unlock?.()
    } catch {
      // ignore
    }
  } else if (nativeFs) {
    isFullscreen.value = true
    document.documentElement.classList.add('fpv-fullscreen')
  }
  syncViewport()
}

async function toggleFullscreen(): Promise<void> {
  const doc = document as Document & {
    webkitExitFullscreen?: () => Promise<void> | void
  }
  const el = document.documentElement as HTMLElement & {
    webkitRequestFullscreen?: () => Promise<void> | void
  }

  if (isFullscreen.value) {
    isFullscreen.value = false
    document.documentElement.classList.remove('fpv-fullscreen')
    try {
      const ori = screen.orientation as ScreenOrientation & { unlock?: () => void }
      ori?.unlock?.()
    } catch {
      // ignore
    }
    try {
      if (getFullscreenElement()) {
        if (document.exitFullscreen) await document.exitFullscreen()
        else if (doc.webkitExitFullscreen) await doc.webkitExitFullscreen()
      }
    } catch {
      // ignore
    }
    return
  }

  isFullscreen.value = true
  document.documentElement.classList.add('fpv-fullscreen')
  try {
    if (el.requestFullscreen) {
      await el.requestFullscreen()
    } else if (el.webkitRequestFullscreen) {
      await el.webkitRequestFullscreen()
    }
  } catch {
    // iOS Safari 等不支持原生全屏时自动使用沉浸式全屏回退
  }
  try {
    const ori = screen.orientation as ScreenOrientation & { lock?: (o: string) => Promise<void> }
    if (ori?.lock) {
      await ori.lock('landscape')
    }
  } catch {
    // 不支持锁屏方向时由 portrait-landscape CSS 90° 横屏接管
  }
  syncViewport()
}

async function onExitToHome(): Promise<void> {
  // 退出底盘页前先恢复顶栏显示并退出全屏，确保 AppHeader 滑块立即对齐「主页」
  document.documentElement.classList.remove('base-mobile-immersive')
  document.documentElement.classList.remove('fpv-fullscreen')
  if (isFullscreen.value) {
    await toggleFullscreen()
  }
  await router.push('/')
}

async function onMobileEstop(): Promise<void> {
  resetAllInputs()
  try {
    await Promise.allSettled([
      api('/api/emergency-stop', 'POST'),
      triggerBaseEstop(),
    ])
    message.warning('已触发全局急停')
  } catch (err) {
    message.error(errorMessage(err))
  }
}

const GEARS = [
  { id: 'slow', label: '慢', lin: 0.14, ang: 0.8 },
  { id: 'mid', label: '中', lin: 0.28, ang: 1.4 },
  { id: 'fast', label: '快', lin: 0.45, ang: 2.0 },
] as const
const gearId = ref<'slow' | 'mid' | 'fast'>('mid')
const currentGear = computed(() => GEARS.find((g) => g.id === gearId.value) ?? GEARS[1])

// 后端流恒定 rotate=0（不重启 GStreamer），旋转采用 GPU CSS transform 0ms 切换
const camDevice = ref<string | null>(null)
const camWidth = ref(640)
const camHeight = ref(480)
const camFps = ref(30)
const camRotate = ref(0)
const cameraOn = ref(true)
const camLive = ref(false)
const camError = ref(false)
const camProbing = ref(false)
const camFill = ref(true)
const camNonce = ref(Date.now())

const standbyTitle = computed(() => {
  if (!cameraOn.value) return '前置画面已暂停'
  if (!camDevice.value) return '未检测到前置 RGB 相机'
  return '前置相机信号中断'
})

const standbyDesc = computed(() => {
  if (!cameraOn.value) return '点击下方按钮即可恢复实时 FPV 视野'
  if (!camDevice.value) return '请确认底盘 USB 摄像头已接入，或前往设置指定设备'
  return `无法读取 ${camDevice.value}，请检查线缆或重试连接`
})

function onCamLoad(): void {
  camLive.value = true
  camError.value = false
}

function onCamError(): void {
  camLive.value = false
  camError.value = true
}

try {
  const savedRot = Number(localStorage.getItem(ROTATE_STORAGE_KEY))
  if ([0, 90, 180, 270].includes(savedRot)) {
    camRotate.value = savedRot
  }
} catch {
  // ignore
}

const streamUrl = computed(() => {
  if (!camDevice.value) return ''
  const qs = new URLSearchParams({
    device: camDevice.value,
    width: String(camWidth.value),
    height: String(camHeight.value),
    fps: String(camFps.value),
    rotate: '0',
    t: String(camNonce.value),
  })
  return `/api/camera/stream?${qs.toString()}`
})

const imgTransformStyle = computed(() => ({
  transform: camRotate.value ? `rotate(${camRotate.value}deg)` : 'none',
}))

async function refreshCamera(): Promise<void> {
  try {
    const info = await fetchBaseCameraInfo()
    const changed = info.device !== camDevice.value || info.width !== camWidth.value || info.height !== camHeight.value
    camDevice.value = info.device
    camWidth.value = info.width || 640
    camHeight.value = info.height || 480
    camFps.value = info.fps || 30
    if (localStorage.getItem(ROTATE_STORAGE_KEY) === null && typeof info.rotate === 'number') {
      camRotate.value = info.rotate
    }
    if (changed) {
      camNonce.value = Date.now()
    }
  } catch {
    // ignore
  }
}

function onFlipRotate(): void {
  const next = (camRotate.value + 180) % 360
  camRotate.value = next
  try {
    localStorage.setItem(ROTATE_STORAGE_KEY, String(next))
  } catch {
    // ignore
  }
}

function toggleCamera(): void {
  cameraOn.value = !cameraOn.value
  if (cameraOn.value) {
    camLive.value = false
    camError.value = false
    camNonce.value = Date.now()
  }
}

function reloadCamera(): void {
  camLive.value = false
  camError.value = false
  void resetBaseCameraWb(camDevice.value).catch(() => {})
  camNonce.value = Date.now()
}

async function retryCamera(): Promise<void> {
  camProbing.value = true
  camLive.value = false
  camError.value = false
  try {
    await refreshCamera()
    camNonce.value = Date.now()
  } finally {
    camProbing.value = false
  }
}

// 左上角腕部相机画中画状态
const wristDevice = ref('')
const wristResolution = ref('640x480')
const wristRotation = ref(0)
const wristLive = ref(false)
const wristError = ref(false)
const wristNonce = ref(Date.now())
const wristCollapsed = ref(false)
const wristExpanded = ref(false)
let wristRetryTimer: ReturnType<typeof setTimeout> | null = null

const wristStreamUrl = computed(() => {
  if (!viewActive.value || wristCollapsed.value || !wristDevice.value) return ''
  const [w, h] = wristResolution.value.split('x').map(Number)
  const qs = new URLSearchParams({
    device: wristDevice.value,
    width: String(w || 640),
    height: String(h || 480),
    fps: '30',
    max_fps: '15',
    rotate: String(wristRotation.value || 0),
    t: String(wristNonce.value),
  })
  return `/api/camera/stream?${qs.toString()}`
})

function clearWristRetry(): void {
  if (wristRetryTimer) {
    clearTimeout(wristRetryTimer)
    wristRetryTimer = null
  }
}

function onWristLoad(): void {
  clearWristRetry()
  wristLive.value = true
  wristError.value = false
}

function onWristError(): void {
  wristLive.value = false
  wristError.value = true
  if (!viewActive.value || wristCollapsed.value || !wristDevice.value) return
  if (wristRetryTimer) return
  wristRetryTimer = setTimeout(() => {
    wristRetryTimer = null
    if (viewActive.value && !wristCollapsed.value && wristDevice.value) {
      wristError.value = false
      wristNonce.value = Date.now()
    }
  }, 2000)
}

async function loadWristCamera(): Promise<void> {
  try {
    const s = await api<SettingsResponse>('/api/settings')
    const dev = (s.camera_device || '').trim()
    const res = s.camera_resolution || '640x480'
    const rot = Number(s.camera_rotation || 0)
    const changed = dev !== wristDevice.value || res !== wristResolution.value || rot !== wristRotation.value
    wristDevice.value = dev
    wristResolution.value = res
    wristRotation.value = rot
    if (changed || wristError.value) {
      wristError.value = false
      wristNonce.value = Date.now()
    }
  } catch {
    // 忽略瞬时网络错误
  }
}

function reconnectWrist(): void {
  clearWristRetry()
  wristLive.value = false
  wristError.value = false
  void loadWristCamera().finally(() => {
    wristNonce.value = Date.now()
  })
}

function expandWristPip(): void {
  wristCollapsed.value = false
  reconnectWrist()
}

async function openWristCameraSettings(): Promise<void> {
  document.documentElement.classList.remove('base-mobile-immersive')
  document.documentElement.classList.remove('fpv-fullscreen')
  if (isFullscreen.value) {
    await toggleFullscreen()
  }
  await router.push({ path: '/settings', query: { tab: 'camera' } })
}

async function openBaseCameraSettings(): Promise<void> {
  document.documentElement.classList.remove('base-mobile-immersive')
  document.documentElement.classList.remove('fpv-fullscreen')
  if (isFullscreen.value) {
    await toggleFullscreen()
  }
  await router.push({ path: '/settings', query: { tab: 'base_camera' } })
}

async function onResetWb(): Promise<void> {
  try {
    const res = await resetBaseCameraWb(camDevice.value)
    message.success(res.ok ? '已恢复自动白平衡' : '未支持白平衡重置')
  } catch (err) {
    message.error(errorMessage(err))
  }
}

async function onQuickConnect(): Promise<void> {
  try {
    await connectBaseSerial()
    message.success('串口已连接')
  } catch (err) {
    message.error(errorMessage(err))
  }
}

async function onClearEstop(): Promise<void> {
  try {
    await clearBaseEstop()
    message.success('已解除底盘急停')
  } catch (err) {
    message.error(errorMessage(err))
  }
}

async function onToggleTorque(): Promise<void> {
  try {
    const next = !status.value.torque_enabled
    await setBaseTorque(next)
    message.info(next ? '已恢复三轮力矩' : '已释放三轮力矩')
  } catch (err) {
    message.error(errorMessage(err))
  }
}

// 独立多指触控：移动方向键（padPointerId）与视角转向键（rotPointerId）互不干扰，支持同时按住
const rotHold = ref<0 | 1 | -1>(0)
const padHold = ref<'w' | 's' | 'a' | 'd' | null>(null)
const pressedKeys = reactive(new Set<string>())
const gamepadName = ref<string | null>(null)

let rotPointerId: number | null = null
let padPointerId: number | null = null

function onRotHoldDown(dir: 1 | -1, e: PointerEvent): void {
  rotPointerId = e.pointerId
  rotHold.value = dir
  try {
    ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
  } catch {
    // ignore
  }
}

function onRotHoldUp(e: PointerEvent): void {
  if (rotPointerId !== null && e.pointerId !== rotPointerId) return
  rotPointerId = null
  rotHold.value = 0
}

function onPadHoldDown(dir: 'w' | 's' | 'a' | 'd', e: PointerEvent): void {
  padPointerId = e.pointerId
  padHold.value = dir
  try {
    ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
  } catch {
    // ignore
  }
}

function onPadHoldUp(e: PointerEvent): void {
  if (padPointerId !== null && e.pointerId !== padPointerId) return
  padPointerId = null
  padHold.value = null
}

function resetAllInputs(): void {
  pressedKeys.clear()
  padHold.value = null
  rotHold.value = 0
  padPointerId = null
  rotPointerId = null
  sendBaseStop()
}

function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false
  const tag = target.tagName
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || target.isContentEditable
}

function onKeyDown(e: KeyboardEvent): void {
  if (!viewActive.value || isEditableTarget(e.target)) return
  if (e.code === 'Escape' && isFullscreen.value) {
    void toggleFullscreen()
    return
  }
  if (e.code === 'Space') {
    e.preventDefault()
    resetAllInputs()
    return
  }
  if (['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyQ', 'KeyE'].includes(e.code)) {
    e.preventDefault()
    pressedKeys.add(e.code)
  }
}

function onKeyUp(e: KeyboardEvent): void {
  if (pressedKeys.has(e.code)) {
    pressedKeys.delete(e.code)
  }
}

function onWindowBlur(): void {
  if (viewActive.value) resetAllInputs()
}

function readGamepadAxes(): { nx: number; ny: number; no: number } {
  const pads = navigator.getGamepads ? navigator.getGamepads() : []
  const gp = pads.find((p) => p && p.connected)
  if (!gp) {
    gamepadName.value = null
    return { nx: 0, ny: 0, no: 0 }
  }
  gamepadName.value = gp.id
  const dead = (v: number) => (Math.abs(v) < 0.14 ? 0 : v)
  return {
    nx: -dead(gp.axes[1] || 0),
    ny: -dead(gp.axes[0] || 0),
    no: -dead(gp.axes[2] || 0),
  }
}

let driveTimer: ReturnType<typeof setInterval> | null = null
let wasActiveCmd = false

function computeDesired(): { vx: number; vy: number; omega: number; active: boolean } {
  let nx = 0
  let ny = 0
  let no = 0

  if (pressedKeys.has('KeyW') || padHold.value === 'w') nx += 1
  if (pressedKeys.has('KeyS') || padHold.value === 's') nx -= 1
  if (pressedKeys.has('KeyA') || padHold.value === 'a') ny += 1
  if (pressedKeys.has('KeyD') || padHold.value === 'd') ny -= 1
  if (pressedKeys.has('KeyQ') || rotHold.value === 1) no += 1
  if (pressedKeys.has('KeyE') || rotHold.value === -1) no -= 1

  const gp = readGamepadAxes()
  if (Math.abs(gp.nx) > 0 || Math.abs(gp.ny) > 0 || Math.abs(gp.no) > 0) {
    nx = gp.nx
    ny = gp.ny
    no = gp.no
  }

  const norm = Math.hypot(nx, ny)
  if (norm > 1) {
    nx /= norm
    ny /= norm
  }
  no = Math.max(-1, Math.min(1, no))

  const active = Math.abs(nx) > 0.02 || Math.abs(ny) > 0.02 || Math.abs(no) > 0.02
  const g = currentGear.value
  return {
    vx: nx * g.lin,
    vy: ny * g.lin,
    omega: no * g.ang,
    active,
  }
}

function startDriveLoop(): void {
  if (driveTimer) return
  driveTimer = setInterval(() => {
    if (!viewActive.value) return
    const cmd = computeDesired()
    if (cmd.active) {
      if (status.value.connected && !status.value.estop) {
        sendBaseVelocity(cmd.vx, cmd.vy, cmd.omega)
        wasActiveCmd = true
      }
    } else if (wasActiveCmd) {
      sendBaseStop()
      wasActiveCmd = false
    }
  }, 50)
}

function stopDriveLoop(): void {
  if (driveTimer) {
    clearInterval(driveTimer)
    driveTimer = null
  }
  if (wasActiveCmd) {
    sendBaseStop()
    wasActiveCmd = false
  }
}

const canDrive = computed(() => status.value.connected && !status.value.estop)

function fmtVel(v: number): string {
  const clean = Math.abs(v) < 0.005 ? 0 : v
  return clean.toFixed(2)
}

const displayVx = computed(() => (Math.abs(status.value.commanded.vx) > 0.005 ? status.value.commanded.vx : status.value.actual.vx))
const displayVy = computed(() => (Math.abs(status.value.commanded.vy) > 0.005 ? status.value.commanded.vy : status.value.actual.vy))
const displayOmega = computed(() => (Math.abs(status.value.commanded.omega) > 0.005 ? status.value.commanded.omega : status.value.actual.omega))

const isMoving = computed(() => Math.abs(displayVx.value) > 0.01 || Math.abs(displayVy.value) > 0.01 || Math.abs(displayOmega.value) > 0.02)

const driveBadgeText = computed(() => {
  if (status.value.estop) return '急停'
  if (!status.value.connected) return '未连机'
  return isMoving.value ? '运行' : '待机'
})

const driveBadgeClass = computed(() => {
  if (status.value.estop) return 'danger'
  if (!status.value.connected) return 'muted'
  return isMoving.value ? 'live' : ''
})

const djiStatusLabel = computed(() => {
  if (status.value.estop) return 'E-STOP'
  if (!status.value.connected) return 'OFFLINE'
  return isMoving.value ? 'ACTIVE' : 'READY'
})

const djiStatusClass = computed(() => {
  if (status.value.estop) return 'danger'
  if (!status.value.connected) return 'warn'
  return 'ok'
})

const busVoltageText = computed(() => {
  const v = status.value.health.min_voltage
  return v !== null ? `${v.toFixed(1)}V` : '--'
})

function openDesktopInspector(): void {
  if (!mobileRailOpen.value) {
    railMode.value = 'debug'
    mobileRailOpen.value = true
  } else {
    mobileRailOpen.value = false
  }
}

const maxWheelTempText = computed(() => {
  const t = status.value.health.max_temperature
  return t !== null ? `${t}°C` : ''
})

const hwHealthClass = computed(() => {
  const lvl = status.value.health.level
  if (lvl === 'critical') return 'danger'
  if (lvl === 'warn') return 'warn'
  return ''
})

const batteryBarWidth = computed(() => {
  const v = status.value.health.min_voltage
  if (v === null) return 2
  const pct = Math.max(0.15, Math.min(1, (v - 10.0) / 2.6))
  return Number((pct * 10.4).toFixed(1))
})

function wheelBarStyle(spd: number): Record<string, string> {
  const maxR = Math.max(500, status.value.safety.max_raw_speed)
  const pct = Math.min(50, (Math.abs(spd) / maxR) * 50)
  return {
    left: spd >= 0 ? '50%' : `${(50 - pct).toFixed(1)}%`,
    width: `${pct.toFixed(1)}%`,
  }
}

// 移动端右上角：机械臂简化智能体状态与轮询
const agentPanelOpen = ref(false)
const agentInputRef = ref<HTMLInputElement | null>(null)
const agentInstruction = ref('')
const agentSubmitting = ref(false)
const agentStopping = ref(false)
const agentResetting = ref(false)
const agentState = ref<AgentRunStatusResponse | null>(null)
let agentPollTimer: ReturnType<typeof setInterval> | null = null

const agentRunning = computed(() => Boolean(agentState.value?.running))
const agentStepCount = computed(() => agentState.value?.step_count ?? 0)

const agentHeaderText = computed(() => {
  if (agentRunning.value) return `执行中 · 第 ${agentStepCount.value} 步`
  const st = agentState.value?.status
  if (st === 'success') return '已完成'
  if (st === 'aborted') return '已停止'
  if (st === 'failed' || st === 'error') return '执行异常'
  return '机械臂智能体'
})

const agentFeedbackText = computed(() => {
  const s = agentState.value
  if (!s) return ''
  if (s.error) return s.error
  if (s.running && s.steps?.length) {
    const last = s.steps[s.steps.length - 1]
    const action = (last as unknown as Record<string, unknown>)?.tool_name || (last as unknown as Record<string, unknown>)?.action || ''
    const note = (last as unknown as Record<string, unknown>)?.thought || (last as unknown as Record<string, unknown>)?.message || ''
    const brief = [action, note].filter(Boolean).join(' · ')
    return brief || `正在执行：${s.instruction}`
  }
  if (s.summary) return s.summary
  return ''
})

const agentFeedbackClass = computed(() => {
  const st = agentState.value?.status
  if (st === 'failed' || st === 'error') return 'err'
  if (st === 'success') return 'ok'
  return ''
})

async function pollAgentStatus(): Promise<void> {
  try {
    agentState.value = await api<AgentRunStatusResponse>('/api/agent/run/status')
    if (!agentState.value.running && !agentPanelOpen.value) {
      stopAgentPoll()
    }
  } catch {
    // ignore
  }
}

function startAgentPoll(): void {
  void pollAgentStatus()
  if (agentPollTimer) return
  agentPollTimer = setInterval(() => {
    void pollAgentStatus()
  }, 1000)
}

function stopAgentPoll(): void {
  if (agentPollTimer) {
    clearInterval(agentPollTimer)
    agentPollTimer = null
  }
}

function toggleAgentPanel(): void {
  agentPanelOpen.value = !agentPanelOpen.value
  if (agentPanelOpen.value) {
    mobileRailOpen.value = false
    startAgentPoll()
    setTimeout(() => agentInputRef.value?.focus(), 60)
  } else if (!agentRunning.value) {
    stopAgentPoll()
  }
}

async function onAgentSubmit(): Promise<void> {
  const text = agentInstruction.value.trim()
  if (!text || agentRunning.value || agentSubmitting.value) return
  resetAllInputs()
  agentInputRef.value?.blur()
  agentSubmitting.value = true
  try {
    await api('/api/agent/run', 'POST', {
      instruction: text,
      max_motion_s: 45,
      dry_run: false,
      camera_view: 'wrist_eye_in_hand',
    })
    startAgentPoll()
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    agentSubmitting.value = false
  }
}

async function onAgentStop(): Promise<void> {
  agentStopping.value = true
  try {
    await api('/api/agent/stop', 'POST')
    await pollAgentStatus()
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    agentStopping.value = false
  }
}

async function onAgentReset(): Promise<void> {
  agentResetting.value = true
  try {
    await api('/api/agent/reset', 'POST')
    message.success('机械臂已归位')
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    agentResetting.value = false
  }
}

const scanning = ref(false)
const scanRows = ref<BusScanRow[]>([])
const initingWheels = ref(false)
const testingId = ref<number | null>(null)
const assignTargetId = ref(7)
const assigningId = ref(false)

async function onScanBus(): Promise<void> {
  scanning.value = true
  try {
    const res = await scanBaseBus()
    scanRows.value = res.servos || []
    message.success(`检测到 ${scanRows.value.length} 颗舵机`)
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    scanning.value = false
  }
}

async function onInitWheels(): Promise<void> {
  initingWheels.value = true
  try {
    const res = await initBaseWheels()
    if (res.ok) {
      message.success('三轮已设为速度模式')
    } else {
      const errs = res.results.filter((r) => !r.ok).map((r) => `#${r.id}: ${r.error}`).join('；')
      message.warning(`部分写入失败：${errs}`)
    }
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    initingWheels.value = false
  }
}

async function onTestWheel(id: number, rawSpeed: number): Promise<void> {
  testingId.value = id
  try {
    await testBaseWheel(id, rawSpeed, 450)
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    testingId.value = null
  }
}

async function onAssignId(): Promise<void> {
  assigningId.value = true
  try {
    const res = await assignBaseMotorId(assignTargetId.value)
    message.success(`已将舵机 #${res.old_id} 改为 #${res.new_id}`)
    await onScanBus()
  } catch (err) {
    message.error(errorMessage(err))
  } finally {
    assigningId.value = false
  }
}

function activateCockpit(): void {
  if (viewActive.value) return
  viewActive.value = true
  syncViewport()
  document.documentElement.classList.add('base-mobile-immersive')
  retainBaseSocket()
  void refreshCamera()
  void loadWristCamera()
  startDriveLoop()
}

function deactivateCockpit(): void {
  if (!viewActive.value) return
  viewActive.value = false
  mobileRailOpen.value = false
  agentPanelOpen.value = false
  stopAgentPoll()
  clearWristRetry()
  wristLive.value = false
  document.documentElement.classList.remove('base-mobile-immersive')
  document.documentElement.classList.remove('fpv-fullscreen')
  if (isFullscreen.value) {
    isFullscreen.value = false
    try {
      const ori = screen.orientation as ScreenOrientation & { unlock?: () => void }
      ori?.unlock?.()
      if (getFullscreenElement() && document.exitFullscreen) {
        void document.exitFullscreen()
      }
    } catch {
      // ignore
    }
  }
  pressedKeys.clear()
  padHold.value = null
  rotHold.value = 0
  padPointerId = null
  rotPointerId = null
  stopDriveLoop()
  releaseBaseSocket()
}

onMounted(() => {
  window.addEventListener('keydown', onKeyDown)
  window.addEventListener('keyup', onKeyUp)
  window.addEventListener('blur', onWindowBlur)
  window.addEventListener('resize', syncViewport)
  window.addEventListener('orientationchange', syncViewport)
  document.addEventListener('fullscreenchange', syncFullscreenState)
  document.addEventListener('webkitfullscreenchange', syncFullscreenState)
  activateCockpit()
})

onActivated(() => {
  activateCockpit()
})

onDeactivated(() => {
  deactivateCockpit()
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeyDown)
  window.removeEventListener('keyup', onKeyUp)
  window.removeEventListener('blur', onWindowBlur)
  window.removeEventListener('resize', syncViewport)
  window.removeEventListener('orientationchange', syncViewport)
  document.removeEventListener('fullscreenchange', syncFullscreenState)
  document.removeEventListener('webkitfullscreenchange', syncFullscreenState)
  deactivateCockpit()
})
</script>

<style>
/* 全屏与移动端沉浸式横屏底盘页自动隐藏全局顶栏 */
html.fpv-fullscreen .app-header {
  display: none !important;
}
@media (max-width: 960px), (max-height: 520px) {
  html.base-mobile-immersive .app-header {
    display: none !important;
  }
  html.base-mobile-immersive,
  html.base-mobile-immersive body {
    overflow: hidden !important;
    background: #0b1120 !important;
  }
}
</style>

<style scoped>
.cockpit {
  position: relative;
  height: calc(100dvh - 58px);
  display: block;
  background: #0b1120;
  overflow: hidden;
  -webkit-user-select: none;
  user-select: none;
  -webkit-touch-callout: none;
}

.cockpit.is-fullscreen {
  position: fixed;
  inset: 0;
  width: 100vw;
  height: 100dvh;
  z-index: 60;
}

.fpv-stage {
  position: relative;
  width: 100%;
  height: 100%;
  background: #0b1120;
  overflow: hidden;
}

.fpv-img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  display: block;
  will-change: transform;
  transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
}
.fpv-img.cover {
  object-fit: cover;
}

.fpv-standby {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background:
    radial-gradient(circle at 50% 44%, rgba(30, 41, 59, 0.56) 0%, rgba(11, 17, 32, 0.96) 70%),
    radial-gradient(rgba(148, 163, 184, 0.12) 1px, transparent 1px);
  background-size: 100% 100%, 22px 22px;
}

.standby-core {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  max-width: 320px;
  gap: 6px;
}

.standby-orb {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.14);
  box-shadow: 0 0 0 8px rgba(255, 255, 255, 0.025);
  color: rgba(226, 232, 240, 0.78);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 8px;
}
.standby-orb.paused {
  color: rgba(248, 250, 252, 0.88);
}
.standby-orb svg {
  width: 24px;
  height: 24px;
}

.standby-title {
  font-size: 15px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: #f8fafc;
}

.standby-desc {
  font-size: 12.5px;
  line-height: 1.5;
  color: rgba(148, 163, 184, 0.92);
}

.standby-actions {
  margin-top: 10px;
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.standby-btn {
  height: 34px;
  padding: 0 16px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.12s ease, background-color 0.15s ease, border-color 0.15s ease;
}
.standby-btn:active {
  transform: scale(0.96);
}
.standby-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.standby-btn.primary {
  border: none;
  background: rgba(255, 255, 255, 0.94);
  color: #0f172a;
}
.standby-btn.primary:hover {
  background: #ffffff;
}
.standby-btn.ghost {
  border: 1px solid rgba(255, 255, 255, 0.18);
  background: rgba(15, 23, 42, 0.48);
  color: #e2e8f0;
}
.standby-btn.ghost:hover {
  background: rgba(255, 255, 255, 0.12);
  border-color: rgba(255, 255, 255, 0.3);
}

.fpv-vignette {
  pointer-events: none;
  position: absolute;
  inset: 0;
  background: linear-gradient(180deg, rgba(8, 12, 22, 0.42) 0%, transparent 18%, transparent 72%, rgba(8, 12, 22, 0.48) 100%);
}

.dji-reticle,
.dji-top-bar,
.dji-dpad,
.dji-bottom-center,
.dji-turn-pad,
.dji-agent-fab,
.dji-agent-panel,
.mobile-cam-tools {
  display: none;
}

/* 桌面端顶部悬浮控制台：三段平衡布局 */
.hud-top {
  position: absolute;
  top: 16px;
  left: 18px;
  right: 18px;
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 12px;
  pointer-events: none;
  z-index: 6;
}

.cam-pill {
  justify-self: start;
}

.hud-top-center {
  justify-self: center;
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.desktop-hw-dock {
  justify-self: end;
  height: 38px;
  padding: 0 6px 0 13px;
  gap: 10px;
}

.hud-pill,
.hud-alert {
  pointer-events: auto;
  height: 38px;
  padding: 0 12px;
  border-radius: 999px;
  background: rgba(11, 17, 32, 0.56);
  backdrop-filter: blur(18px) saturate(1.55);
  -webkit-backdrop-filter: blur(18px) saturate(1.55);
  border: 1px solid rgba(255, 255, 255, 0.14);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.24), inset 0 1px 0 rgba(255, 255, 255, 0.08);
  color: #f8fafc;
  font-size: 12px;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.hud-alert.danger {
  background: rgba(185, 28, 28, 0.86);
  border-color: rgba(254, 202, 202, 0.35);
}
.hud-alert.warn {
  background: rgba(180, 83, 9, 0.84);
  border-color: rgba(253, 230, 138, 0.3);
}
.hud-alert.info {
  background: rgba(15, 23, 42, 0.78);
}

.hud-inline-action {
  height: 22px;
  padding: 0 9px;
  border: none;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.94);
  color: #0f172a;
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}

.live-dot {
  width: 6.5px;
  height: 6.5px;
  border-radius: 50%;
  background: #64748b;
  flex-shrink: 0;
}
.live-dot.on {
  background: #10b981;
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.28);
}

.hud-sep {
  width: 1px;
  height: 14px;
  background: rgba(255, 255, 255, 0.16);
}

.hud-icon-btn {
  width: 28px;
  height: 28px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: rgba(226, 232, 240, 0.9);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease, transform 0.12s ease;
}
.hud-icon-btn:hover {
  background: rgba(255, 255, 255, 0.15);
  color: #ffffff;
}
.hud-icon-btn:active {
  transform: scale(0.92);
}
.hud-icon-btn.active {
  background: rgba(255, 255, 255, 0.94);
  color: #0f172a;
}
.hud-icon-btn svg {
  width: 14px;
  height: 14px;
}

/* 桌面端右上角硬件状态胶囊 */
.hw-metric {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, monospace);
}
.hw-metric b {
  font-size: 12px;
  font-weight: 600;
  color: #f8fafc;
}
.hw-metric em {
  font-style: normal;
  font-size: 11px;
  color: rgba(203, 213, 225, 0.78);
}
.hw-metric.warn b {
  color: #fcd34d;
}
.hw-metric.danger b {
  color: #fca5a5;
}
.hw-batt-icon {
  width: 16px;
  height: 11px;
  color: #34d399;
}
.hw-metric.warn .hw-batt-icon {
  color: #fbbf24;
}
.hw-metric.danger .hw-batt-icon {
  color: #f87171;
}

.hw-wheels {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}
.hw-wheel-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-variant-numeric: tabular-nums;
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, monospace);
}
.hw-wheel-chip em {
  font-style: normal;
  font-size: 10.5px;
  color: rgba(148, 163, 184, 0.88);
}
.hw-wheel-chip b {
  font-size: 12px;
  font-weight: 600;
  color: rgba(241, 245, 249, 0.92);
  min-width: 14px;
  text-align: right;
}
.hw-wheel-chip.active b {
  color: #34d399;
}
.w-micro-dot {
  width: 5.5px;
  height: 5.5px;
  border-radius: 50%;
  background: #64748b;
}
.w-micro-dot.on {
  background: #10b981;
}

.hw-pill-btn {
  height: 26px;
  padding: 0 10px;
  border: none;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.1);
  color: #f1f5f9;
  font-size: 11.5px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;
}
.hw-pill-btn:hover {
  background: rgba(255, 255, 255, 0.2);
  color: #ffffff;
}
.hw-pill-btn.active {
  background: rgba(255, 255, 255, 0.95);
  color: #0f172a;
}
.hw-pill-btn.warn {
  background: rgba(245, 158, 11, 0.26);
  color: #fde68a;
}
.hw-pill-btn svg {
  width: 13px;
  height: 13px;
}

/* 桌面端底部居中：一体化悬浮操控坞 */
.hud-bottom {
  position: absolute;
  left: 18px;
  right: 18px;
  bottom: max(20px, env(safe-area-inset-bottom));
  display: flex;
  align-items: flex-end;
  justify-content: center;
  pointer-events: none;
  z-index: 6;
}

.desktop-command-dock {
  pointer-events: auto;
  padding: 8px 12px 8px 18px;
  border-radius: 20px;
  background: rgba(11, 17, 32, 0.62);
  backdrop-filter: blur(22px) saturate(1.6);
  -webkit-backdrop-filter: blur(22px) saturate(1.6);
  border: 1px solid rgba(255, 255, 255, 0.15);
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.34), inset 0 1px 0 rgba(255, 255, 255, 0.09);
  display: inline-flex;
  align-items: center;
  gap: 16px;
}

.dock-vel-group {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  color: #f8fafc;
}
.hv-item {
  display: inline-flex;
  align-items: baseline;
  gap: 5px;
}
.hv-item small {
  font-size: 11px;
  font-weight: 500;
  color: rgba(148, 163, 184, 0.92);
}
.hv-item b {
  font-size: 14px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, monospace);
  min-width: 40px;
  text-align: right;
}
.hv-sep {
  width: 1px;
  height: 14px;
  background: rgba(255, 255, 255, 0.12);
}

.dock-divider {
  width: 1px;
  height: 30px;
  background: rgba(255, 255, 255, 0.14);
}

.hud-gears {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 3px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.08);
}
.gear-btn {
  height: 28px;
  padding: 0 12px;
  border: none;
  border-radius: 999px;
  background: transparent;
  color: rgba(226, 232, 240, 0.82);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;
}
.gear-btn:hover {
  color: #ffffff;
}
.gear-btn.active {
  background: #ffffff;
  color: #0f172a;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.22);
}

.dock-keys-cluster {
  display: grid;
  grid-template-columns: repeat(3, 38px);
  gap: 4px;
}

.keycap {
  height: 27px;
  padding: 0 5px;
  border-radius: 7px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: rgba(255, 255, 255, 0.07);
  color: rgba(241, 245, 249, 0.9);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 3px;
  line-height: 1;
  cursor: pointer;
  touch-action: none;
  transition: transform 0.08s ease, background-color 0.12s ease, color 0.12s ease, border-color 0.12s ease;
}
.keycap:hover {
  background: rgba(255, 255, 255, 0.14);
  border-color: rgba(255, 255, 255, 0.26);
}
.keycap b {
  font-size: 11px;
  font-weight: 600;
}
.keycap i {
  font-style: normal;
  font-size: 10.5px;
  opacity: 0.72;
}
.keycap.on {
  background: #ffffff;
  color: #0f172a;
  border-color: #ffffff;
  transform: scale(0.94);
}
.keycap.on i {
  opacity: 0.9;
}

/* 桌面端按需滑出悬浮抽屉（平时完全收起，不占画幅） */
.rail-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(7, 11, 20, 0.22);
  z-index: 20;
}

.telemetry-rail {
  position: absolute;
  top: 66px;
  right: 18px;
  bottom: 18px;
  width: 292px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(22px) saturate(1.5);
  -webkit-backdrop-filter: blur(22px) saturate(1.5);
  border: 1px solid rgba(15, 23, 42, 0.08);
  box-shadow: 0 20px 48px rgba(7, 11, 20, 0.34);
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  z-index: 25;
  opacity: 0;
  pointer-events: none;
  transform: translateX(calc(100% + 28px));
  transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.2s ease;
}
.telemetry-rail.open {
  opacity: 1;
  pointer-events: auto;
  transform: translateX(0);
}

.rail-mode-bar {
  padding: 10px 14px;
  border-bottom: 1px solid #f1f5f9;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.rail-head-actions {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.rail-close-btn {
  width: 28px;
  height: 28px;
  border-radius: 7px;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  color: #475569;
  font-size: 12px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}
.rail-close-btn:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.mode-seg {
  display: inline-flex;
  padding: 2px;
  border-radius: 8px;
  background: #f1f5f9;
  gap: 2px;
}
.seg-btn {
  height: 26px;
  padding: 0 11px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #64748b;
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
}
.seg-btn.active {
  background: #ffffff;
  color: #0f172a;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
}

.torque-mini-btn {
  height: 26px;
  padding: 0 10px;
  border-radius: 7px;
  border: 1px solid #e2e8f0;
  background: #ffffff;
  color: #334155;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
}
.torque-mini-btn.off {
  background: #fef3c7;
  border-color: #fde68a;
  color: #92400e;
}

.rail-block {
  padding: 14px;
  border-bottom: 1px solid #f1f5f9;
}

.block-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.block-title {
  font-size: 12.5px;
  font-weight: 600;
  color: #0f172a;
}

.state-chip {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
  background: #f1f5f9;
  color: #475569;
}
.state-chip.live {
  background: #ecfdf5;
  color: #059669;
}
.state-chip.danger {
  background: #fef2f2;
  color: #dc2626;
}
.state-chip.muted {
  background: #f8fafc;
  color: #94a3b8;
}

.volt-tag {
  font-size: 12px;
  font-weight: 600;
  color: #475569;
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, monospace);
}

.wheel-list {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.wheel-row {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.wr-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12.5px;
}
.wr-name {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-weight: 500;
  color: #0f172a;
}
.wr-name em {
  font-style: normal;
  font-size: 11.5px;
  color: #94a3b8;
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, monospace);
}
.w-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #cbd5e1;
}
.w-dot.on {
  background: #10b981;
}
.wr-spd {
  font-size: 12.5px;
  font-weight: 600;
  color: #0f172a;
  font-variant-numeric: tabular-nums;
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, monospace);
}
.wr-bar {
  position: relative;
  height: 4px;
  border-radius: 2px;
  background: #f1f5f9;
  overflow: hidden;
}
.wr-fill {
  position: absolute;
  top: 0;
  bottom: 0;
  background: #0f172a;
  border-radius: 2px;
}
.wr-meta {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: #94a3b8;
  font-variant-numeric: tabular-nums;
}

.mini-action-btn {
  height: 28px;
  padding: 0 9px;
  border-radius: 6px;
  border: 1px solid #e2e8f0;
  background: #ffffff;
  color: #0f172a;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
}
.mini-action-btn.danger {
  border-color: #fecaca;
  color: #dc2626;
}
.mini-action-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.full-action-btn {
  width: 100%;
  height: 34px;
  border-radius: 8px;
  border: none;
  background: #0f172a;
  color: #ffffff;
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
}
.full-action-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.scan-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.scan-row {
  display: grid;
  grid-template-columns: 32px 34px 1fr 44px;
  align-items: center;
  padding: 4px 0;
  border-bottom: 1px solid #f8fafc;
  font-size: 11.5px;
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, monospace);
}
.scan-id {
  font-weight: 600;
  color: #0f172a;
}
.scan-role {
  font-size: 10.5px;
  font-weight: 600;
  padding: 1px 5px;
  border-radius: 999px;
  text-align: center;
}
.scan-role.arm {
  background: #eff6ff;
  color: #1d4ed8;
}
.scan-role.wheel {
  background: #ecfdf5;
  color: #047857;
}
.scan-role.other {
  background: #f1f5f9;
  color: #64748b;
}
.scan-mode {
  color: #475569;
  text-align: center;
}
.scan-volt {
  color: #64748b;
  text-align: right;
}

.test-wheel-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.tw-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.tw-label {
  font-size: 12.5px;
  color: #0f172a;
  font-weight: 500;
}
.tw-btns {
  display: flex;
  gap: 6px;
}

.assign-row {
  display: flex;
  gap: 6px;
}
.assign-select {
  flex: 1;
  min-width: 0;
  height: 28px;
  padding: 0 6px;
  border-radius: 6px;
  border: 1px solid #cbd5e1;
  background: #ffffff;
  color: #0f172a;
  font-size: 12px;
}

/* 左上角腕部视角画中画（PC 默认） */
.wrist-pip {
  position: absolute;
  top: 66px;
  left: 16px;
  width: clamp(232px, 21vw, 312px);
  aspect-ratio: 4 / 3;
  border-radius: 14px;
  overflow: hidden;
  background: rgba(10, 15, 28, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.16);
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.08);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  z-index: 8;
  transition: width 0.22s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.18s ease, box-shadow 0.18s ease;
}
.wrist-pip:hover {
  border-color: rgba(255, 255, 255, 0.28);
}
.wrist-pip.expanded {
  width: clamp(340px, 34vw, 480px);
  z-index: 11;
}
.wrist-pip-img {
  width: 100%;
  height: 100%;
  display: block;
  object-fit: cover;
  user-select: none;
  background: #060913;
}
.wrist-pip-empty {
  width: 100%;
  height: 100%;
  padding: 28px 12px 12px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  color: rgba(203, 213, 225, 0.85);
  font-size: 11.5px;
  text-align: center;
}
.wrist-pip-empty svg {
  width: 22px;
  height: 22px;
  color: rgba(148, 163, 184, 0.8);
}
.wrist-pip-empty-actions {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-top: 2px;
}
.wp-chip {
  height: 22px;
  padding: 0 9px;
  border-radius: 999px;
  border: none;
  background: rgba(255, 255, 255, 0.92);
  color: #0f172a;
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
}
.wp-chip.ghost {
  background: rgba(255, 255, 255, 0.12);
  color: #e2e8f0;
  border: 1px solid rgba(255, 255, 255, 0.18);
}
.wrist-pip-bar {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 30px;
  padding: 0 6px 0 9px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: linear-gradient(180deg, rgba(6, 10, 20, 0.72) 0%, rgba(6, 10, 20, 0) 100%);
  pointer-events: none;
}
.wp-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.03em;
  color: rgba(248, 250, 252, 0.94);
  text-shadow: 0 1px 3px rgba(0, 0, 0, 0.7);
}
.wp-actions {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  pointer-events: auto;
  opacity: 0.72;
  transition: opacity 0.15s ease;
}
.wrist-pip:hover .wp-actions {
  opacity: 1;
}
.wp-btn {
  width: 22px;
  height: 22px;
  padding: 0;
  border: none;
  border-radius: 6px;
  background: rgba(15, 23, 42, 0.56);
  color: rgba(241, 245, 249, 0.94);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: background-color 0.14s ease, transform 0.12s ease;
}
.wp-btn:hover {
  background: rgba(255, 255, 255, 0.22);
}
.wp-btn:active {
  transform: scale(0.92);
}
.wp-btn svg {
  width: 12px;
  height: 12px;
}
.wrist-pip-pill {
  position: absolute;
  top: 66px;
  left: 16px;
  height: 30px;
  padding: 0 12px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.18);
  background: rgba(15, 23, 42, 0.62);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.34);
  color: #f8fafc;
  font-size: 11.5px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  z-index: 8;
  transition: background-color 0.15s ease, transform 0.12s ease;
}
.wrist-pip-pill:hover {
  background: rgba(15, 23, 42, 0.8);
}
.wrist-pip-pill:active {
  transform: scale(0.96);
}

/* =========================================================
   移动端 DJI 全屏横屏纯方向箭头操控台
   ========================================================= */
@media (max-width: 960px), (max-height: 520px) {
  .cockpit {
    position: fixed;
    inset: 0;
    width: 100vw;
    height: 100dvh;
    grid-template-columns: 1fr;
    z-index: 40;
  }

  /* 竖屏状态下自动旋转 90° 呈标准横屏视口 */
  .cockpit.portrait-landscape {
    top: 50%;
    left: 50%;
    right: auto;
    bottom: auto;
    width: 100dvh;
    height: 100vw;
    transform: translate(-50%, -50%) rotate(90deg);
    transform-origin: center center;
  }

  .desktop-hud-top,
  .desktop-command-dock {
    display: none;
  }

  /* 中心微光光学准星 */
  .dji-reticle {
    display: block;
    position: absolute;
    top: 50%;
    left: 50%;
    width: 56px;
    height: 56px;
    transform: translate(-50%, -50%);
    pointer-events: none;
    z-index: 2;
    opacity: 0.72;
  }

  /* 极简无框顶部遥测条 */
  .dji-top-bar {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 44px;
    padding: 0 max(16px, env(safe-area-inset-right)) 0 max(16px, env(safe-area-inset-left));
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: 8px;
    background: linear-gradient(180deg, rgba(6, 10, 18, 0.65) 0%, rgba(6, 10, 18, 0) 100%);
    z-index: 6;
    pointer-events: none;
  }

  .dji-top-left,
  .dji-top-right {
    display: flex;
    align-items: center;
    gap: 7px;
    pointer-events: auto;
  }
  .dji-top-right {
    justify-content: flex-end;
  }

  .dji-status-badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: rgba(248, 250, 252, 0.94);
    text-shadow: 0 1px 4px rgba(0, 0, 0, 0.65);
  }
  .dji-status-badge.danger {
    color: #fca5a5;
  }
  .dji-status-badge.warn {
    color: #fcd34d;
  }

  .dji-chip-btn {
    height: 24px;
    padding: 0 9px;
    border: none;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
  }
  .dji-chip-btn.warn {
    background: rgba(255, 255, 255, 0.92);
    color: #0f172a;
  }

  .dji-estop-chip {
    height: 28px;
    padding: 0 11px;
    border: 1px solid rgba(254, 202, 202, 0.42);
    border-radius: 999px;
    background: rgba(220, 38, 38, 0.86);
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    color: #ffffff;
    font-size: 11.5px;
    font-weight: 700;
    letter-spacing: 0.04em;
    cursor: pointer;
  }

  .dji-telemetry-inline {
    display: inline-flex;
    align-items: center;
    gap: 10px;
    color: rgba(255, 255, 255, 0.94);
    text-shadow: 0 1px 5px rgba(0, 0, 0, 0.72);
    font-variant-numeric: tabular-nums;
    font-family: var(--font-mono, ui-monospace, SFMono-Regular, monospace);
  }
  .dji-telemetry-inline span {
    display: inline-flex;
    align-items: baseline;
    gap: 4px;
  }
  .dji-telemetry-inline em {
    font-style: normal;
    font-size: 10px;
    color: rgba(203, 213, 225, 0.78);
    font-family: inherit;
  }
  .dji-telemetry-inline b {
    font-size: 12.5px;
    font-weight: 600;
    min-width: 32px;
  }
  .dji-dot-sep {
    width: 2px;
    height: 2px;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.35);
  }

  .dji-ghost-icon {
    width: 30px;
    height: 30px;
    padding: 0;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 50%;
    background: rgba(15, 23, 42, 0.34);
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    color: rgba(248, 250, 252, 0.92);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
  }
  .dji-ghost-icon.active {
    background: rgba(255, 255, 255, 0.92);
    color: #0f172a;
    border-color: rgba(255, 255, 255, 0.92);
  }
  .dji-ghost-icon svg {
    width: 14px;
    height: 14px;
  }

  .dji-volt-trigger {
    height: 30px;
    padding: 0 9px;
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.36);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    color: #f8fafc;
    font-size: 11.5px;
    font-weight: 600;
    font-family: var(--font-mono, ui-monospace, SFMono-Regular, monospace);
    display: inline-flex;
    align-items: center;
    gap: 5px;
    cursor: pointer;
  }
  .dji-batt-icon {
    width: 16px;
    height: 11px;
    color: #34d399;
  }
  .dji-more-icon {
    width: 13px;
    height: 13px;
    opacity: 0.78;
  }

  /* 移动端底部：左 4 向方向箭头 + 中 档位拨片 + 右 2 向视角转向箭头 */
  .hud-bottom {
    left: max(22px, env(safe-area-inset-left));
    right: max(22px, env(safe-area-inset-right));
    bottom: max(16px, env(safe-area-inset-bottom));
    align-items: flex-end;
    justify-content: space-between;
    gap: 12px;
  }

  .dji-dpad {
    pointer-events: auto;
    display: grid;
    grid-template-columns: repeat(3, 46px);
    grid-template-rows: repeat(3, 46px);
    gap: 5px;
    flex-shrink: 0;
  }

  .dji-arrow-btn {
    width: 46px;
    height: 46px;
    padding: 0;
    border-radius: 14px;
    border: 1px solid rgba(255, 255, 255, 0.22);
    background: rgba(15, 23, 42, 0.36);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    color: rgba(248, 250, 252, 0.94);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    touch-action: none;
    cursor: pointer;
    transition: transform 0.1s ease, background-color 0.12s ease, color 0.12s ease, border-color 0.12s ease;
  }
  .dji-arrow-btn svg {
    width: 20px;
    height: 20px;
  }
  .dji-arrow-btn.on {
    background: rgba(255, 255, 255, 0.95);
    color: #0f172a;
    border-color: #ffffff;
    transform: scale(0.94);
  }
  .pos-up { grid-column: 2; grid-row: 1; }
  .pos-left { grid-column: 1; grid-row: 2; }
  .dji-dpad-center {
    grid-column: 2;
    grid-row: 2;
    width: 10px;
    height: 10px;
    margin: auto;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.2);
  }
  .pos-right { grid-column: 3; grid-row: 2; }
  .pos-down { grid-column: 2; grid-row: 3; }

  .dji-turn-pad {
    pointer-events: auto;
    display: flex;
    align-items: center;
    gap: 10px;
    padding-bottom: 18px;
    flex-shrink: 0;
  }

  .dji-turn-btn {
    width: 62px;
    height: 62px;
    padding: 0;
    border-radius: 50%;
    border: 1px solid rgba(255, 255, 255, 0.24);
    background: rgba(15, 23, 42, 0.36);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    color: rgba(248, 250, 252, 0.95);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    touch-action: none;
    cursor: pointer;
    transition: transform 0.1s ease, background-color 0.12s ease, color 0.12s ease, border-color 0.12s ease;
  }
  .dji-turn-btn svg {
    width: 24px;
    height: 24px;
  }
  .dji-turn-btn.on {
    background: rgba(255, 255, 255, 0.95);
    color: #0f172a;
    border-color: #ffffff;
    transform: scale(0.94);
  }

  /* 底部居中：大疆式档位拨片 */
  .dji-bottom-center {
    display: flex;
    align-items: center;
    justify-content: center;
    padding-bottom: 4px;
    pointer-events: auto;
  }
  .dji-mode-switch {
    display: inline-flex;
    align-items: center;
    padding: 3px;
    border-radius: 999px;
    background: rgba(15, 23, 42, 0.42);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    border: 1px solid rgba(255, 255, 255, 0.16);
    gap: 2px;
  }
  .dji-mode-btn {
    height: 26px;
    padding: 0 12px;
    border: none;
    border-radius: 999px;
    background: transparent;
    color: rgba(226, 232, 240, 0.78);
    font-size: 11.5px;
    font-weight: 600;
    cursor: pointer;
    transition: background-color 0.16s ease, color 0.16s ease;
  }
  .dji-mode-btn.active {
    background: rgba(255, 255, 255, 0.94);
    color: #0f172a;
  }

  /* 左上角腕部视角画中画（移动端横屏紧凑安全区，避开底部十字方向键） */
  .wrist-pip {
    top: 48px;
    left: max(16px, env(safe-area-inset-left));
    width: clamp(118px, 21vw, 164px);
    max-height: calc(100% - 216px);
    border-radius: 10px;
    z-index: 10;
  }
  .wrist-pip.expanded {
    width: clamp(188px, 36vw, 272px);
    max-height: calc(100% - 148px);
    z-index: 14;
  }
  .wrist-pip-bar {
    height: 24px;
    padding: 0 4px 0 7px;
  }
  .wp-tag {
    font-size: 10px;
  }
  .wp-actions {
    opacity: 0.95;
  }
  .wp-btn {
    width: 20px;
    height: 20px;
  }
  .wp-btn svg {
    width: 11px;
    height: 11px;
  }
  .wrist-pip-empty {
    padding: 20px 6px 6px;
    font-size: 10px;
    gap: 4px;
  }
  .wrist-pip-empty svg {
    width: 16px;
    height: 16px;
  }
  .wp-chip {
    height: 18px;
    padding: 0 7px;
    font-size: 10px;
  }
  .wrist-pip-pill {
    top: 48px;
    left: max(16px, env(safe-area-inset-left));
    height: 26px;
    padding: 0 10px;
    font-size: 11px;
    z-index: 10;
  }

  /* 右上角机械臂智能体悬浮球 + 极简指令浮窗 */
  .dji-agent-fab {
    position: absolute;
    top: 52px;
    right: max(18px, env(safe-area-inset-right));
    width: 44px;
    height: 44px;
    padding: 0;
    border-radius: 50%;
    border: 1px solid rgba(255, 255, 255, 0.26);
    background: rgba(15, 23, 42, 0.54);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.36);
    color: #f8fafc;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    z-index: 12;
    transition: transform 0.16s ease, background-color 0.16s ease, border-color 0.16s ease;
  }
  .dji-agent-fab svg {
    width: 21px;
    height: 21px;
  }
  .dji-agent-fab:active {
    transform: scale(0.92);
  }
  .dji-agent-fab.open {
    background: rgba(255, 255, 255, 0.94);
    color: #0f172a;
    border-color: #ffffff;
  }
  .dji-agent-fab.running {
    border-color: rgba(52, 211, 153, 0.85);
    box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.26), 0 6px 20px rgba(0, 0, 0, 0.36);
  }
  .fab-step-badge {
    position: absolute;
    top: -3px;
    right: -3px;
    min-width: 18px;
    height: 18px;
    padding: 0 4px;
    border-radius: 999px;
    background: #10b981;
    color: #052e16;
    font-size: 10px;
    font-weight: 700;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-family: var(--font-mono, ui-monospace, SFMono-Regular, monospace);
  }

  .dji-agent-panel {
    position: absolute;
    top: 52px;
    right: 72px;
    width: min(336px, calc(100% - 96px));
    padding: 10px 12px;
    border-radius: 16px;
    background: rgba(11, 17, 32, 0.8);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border: 1px solid rgba(255, 255, 255, 0.16);
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
    display: flex;
    flex-direction: column;
    gap: 8px;
    z-index: 14;
    color: #f8fafc;
  }

  .dap-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .dap-title {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    font-weight: 600;
    color: rgba(248, 250, 252, 0.94);
  }
  .dap-head-btns {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .dap-mini-btn {
    height: 24px;
    padding: 0 8px;
    border-radius: 999px;
    border: 1px solid rgba(255, 255, 255, 0.18);
    background: rgba(255, 255, 255, 0.08);
    color: #e2e8f0;
    font-size: 11px;
    font-weight: 500;
    cursor: pointer;
  }
  .dap-mini-btn:disabled {
    opacity: 0.4;
  }
  .dap-close-btn {
    width: 24px;
    height: 24px;
    padding: 0;
    border: none;
    border-radius: 50%;
    background: rgba(255, 255, 255, 0.1);
    color: #cbd5e1;
    font-size: 11px;
    cursor: pointer;
  }

  .dap-form {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .dap-input {
    flex: 1;
    min-width: 0;
    height: 34px;
    padding: 0 11px;
    border-radius: 10px;
    border: 1px solid rgba(255, 255, 255, 0.18);
    background: rgba(255, 255, 255, 0.1);
    color: #ffffff;
    font-size: 13px;
    outline: none;
    -webkit-user-select: text;
    user-select: text;
  }
  .dap-input::placeholder {
    color: rgba(203, 213, 225, 0.62);
  }
  .dap-input:focus {
    border-color: rgba(255, 255, 255, 0.5);
    background: rgba(255, 255, 255, 0.14);
  }

  .dap-action-btn {
    height: 34px;
    padding: 0 13px;
    border: none;
    border-radius: 10px;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
    flex-shrink: 0;
  }
  .dap-action-btn.primary {
    background: #ffffff;
    color: #0f172a;
  }
  .dap-action-btn.danger {
    background: #dc2626;
    color: #ffffff;
  }
  .dap-action-btn:disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }

  .dap-feedback {
    font-size: 11.5px;
    line-height: 1.45;
    color: rgba(226, 232, 240, 0.86);
    padding: 6px 8px;
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.06);
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }
  .dap-feedback.ok {
    color: #6ee7b7;
  }
  .dap-feedback.err {
    color: #fca5a5;
    background: rgba(220, 38, 38, 0.18);
  }

  /* 抽屉置于 cockpit 内部（position: absolute），保证虚拟 90° 横屏时方向完全一致 */
  .rail-backdrop {
    display: block;
    position: absolute;
    inset: 0;
    background: rgba(8, 12, 22, 0.42);
    backdrop-filter: blur(3px);
    z-index: 20;
  }
  .telemetry-rail {
    position: absolute;
    top: 0;
    right: 0;
    bottom: 0;
    width: min(296px, 46%);
    min-width: 248px;
    border-radius: 0;
    z-index: 25;
    border-left: 1px solid #e2e8f0;
    box-shadow: -12px 0 36px rgba(15, 23, 42, 0.22);
    opacity: 1;
    transform: translateX(100%);
    transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1);
  }
  .telemetry-rail.open {
    transform: translateX(0);
  }
  .rail-close-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }
  .mobile-cam-tools {
    display: block;
  }
  .mobile-cam-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 6px;
  }
}
</style>
