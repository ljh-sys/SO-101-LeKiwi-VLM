# SO-101-LeKiwi-VLM

**SO-101-LeKiwi-VLM** 是面向 **SO-101 六自由度机械臂** 与 **LeKiwi 三轮全向移动底盘** 的一体化具身视觉与运动控制台。

系统采用**单后端、模块内解耦**架构：机械臂与底盘共享同一条飞特 STS3215 串口总线与统一相机中心，业务状态与控制闭环相互独立，免登录直达控制界面；同时为桌面端与移动端提供专属交互体验（含移动端横屏全屏 FPV 底盘操控与悬浮机械臂智能体入口）。

---

## 核心特性

- **共享总线分区隔离（零冲突、防飞车）**
  - `/dev/ttyACM0`（1 Mbps）打开时自动按舵机 ID 严格分区：`#1~#6` 划归机械臂位置伺服模式，`#7~#9` 划归三轮全向底盘速度模式并在连接瞬间下发零速。
  - 轮毂速度模式初始化、单轮极性点动、单电机改 ID 均内置 `#1~#6` 机械臂硬保护拦截。
  - 底盘 40 Hz 控制循环采用**空闲静默写入**策略：静止时不发送冗余帧，避免抢占机械臂高频轨迹带宽。
- **多层硬件安全保护**
  - 350 ms 松手看门狗超时自动刹停 + 线速度/角速度斜坡限幅 + 三轮同比例饱和防偏航。
  - 顶部全局**急停**双端联动：同时中断智能体闭环、原地冻结机械臂并释放底盘力矩刹停。
- **桌面端 + 移动端双适配 FPV 底盘驾驶舱**
  - **桌面端**：全画幅前置 RGB 实时画面、左下速度与慢/中/快档位胶囊、右下 `QWE/ASD` 与旋转滑条、游戏手柄支持；右侧 `248px` 精简细线栏内置三轮遥测（转速/负载/温度/总线电压）与总线调试（扫描/轮毂初始化/单轮测试/单电机改 ID）。
  - **移动端**：大疆风格极简全屏横屏操控台（竖屏自动 90° 虚拟横屏并支持原生 Fullscreen 与方向锁定），左下 4 向移动箭头、右下左右视角转向箭头（双指独立 `pointerId` 支持边走边转）、右上角**机械臂智能体悬浮球**（点击直接输入文字驱动机械臂执行任务、归位或停止）。
  - **0 ms GPU 画面翻转与自动白平衡恢复**：后端视频流恒定 `rotate=0` 不重启采集管线，点击旋转按钮纯前端 GPU 瞬时翻转；打开 RGB 相机自动恢复 V4L2 自动白平衡与曝光，消除偏色。
- **视觉大模型闭环智能体与精准标定**
  - 接入 OpenAI / 通义千问 / Gemini / Claude / DeepSeek / Ollama 等多模态模型，支持自然语言任务规划、腕部眼在手 RGB-D 感知与真机闭环抓取。
  - 集成三维数字孪生示教（Three.js URDF 实时联动）、6-DoF 手眼标定、末端标定与硬件 EEPROM 限位自动对齐。
- **免登录开箱即用**
  - 默认开启 `SO101_NO_AUTH=1`，HTTP 与 WebSocket 自动绑定默认操作账号配置，适合局域网开发板直连操控。

---

## 系统架构

```mermaid
flowchart LR
  subgraph Client["前端控制台 (Vue 3 + TypeScript + Ant Design Vue)"]
    Home["主页 (3D 示教与位姿)"]
    BaseUI["底盘 (桌面/移动横屏 FPV + 智能体悬浮球)"]
    AgentUI["智能体 (VLM 闭环抓取)"]
    CalibUI["标定 (手眼 / 末端 / 姿态)"]
    SetUI["设置 (串口 / 底盘 / 相机 / 大模型)"]
  end

  subgraph Backend["统一 FastAPI 后端 (Port 8000)"]
    ArmMod["机械臂模块
runtime / kinematics / motion / agent"]
    BaseMod["底盘独立模块
so101.base (kinematics / controller / v4l2)"]
    Bus["共享 ServoBus (RLock)
ID 1~6 位置模式 | ID 7~9 速度模式"]
    Cam["共享 CameraHub
GStreamer + V4L2 + RealSense"]
    DB[("PostgreSQL
大模型/示教/标定配置")]
    YAML[("config/base.yaml
底盘独立配置")]
  end

  Home & AgentUI & CalibUI & SetUI --> ArmMod
  BaseUI & SetUI --> BaseMod
  ArmMod --> Bus
  BaseMod --> Bus
  ArmMod --> Cam
  BaseMod --> Cam
  ArmMod --> DB
  BaseMod --> YAML
```

---

## 硬件约定

### 1. 共享串口总线（Feetech STS3215 @ 1,000,000 bps）

| 舵机 ID | 归属模块 | 工作模式 | 功能说明 |
| --- | --- | --- | --- |
| `#1 ~ #6` | SO-101 机械臂 | 位置伺服模式 (`Mode = 0`) | 6 自由度关节与夹爪（禁止底盘调试写入） |
| `#7` | LeKiwi 底盘 | 恒速轮毂模式 (`Mode = 1`) | 左前全向轮（安装角 240°） |
| `#8` | LeKiwi 底盘 | 恒速轮毂模式 (`Mode = 1`) | 后方全向轮（安装角 0°） |
| `#9` | LeKiwi 底盘 | 恒速轮毂模式 (`Mode = 1`) | 右前全向轮（安装角 120°） |

### 2. 推荐相机配置

- **腕部相机**：Intel RealSense D405（RGB-D，用于智能体抓取与手眼标定）
- **底盘前置相机**：USB UVC RGB 相机（如 `JYU2C-2083`，640x480 @ 30 fps，通过 `config/base.yaml` 的 `camera.name_hint` 自动匹配）

---

## 目录结构

```text
SO-101-LeKiwi-VLM/
├── backend/
│   ├── pyproject.toml
│   ├── src/so101/
│   │   ├── api/                 # FastAPI 应用工厂与路由 (servo/base/agent/camera/calibration/teach/settings)
│   │   ├── base/                # LeKiwi 底盘独立子模块 (config / kinematics / controller / v4l2)
│   │   ├── agent/               # VLM 闭环规划、工具调度与验证器
│   │   ├── hardware/            # 共享 ServoBus、ArmRuntime、CameraHub、DepthCam
│   │   ├── kinematics/          # SO-101 正逆运动学与坐标系变换
│   │   ├── motion/              # 轨迹插补与抓取/放置原语
│   │   ├── domain/              # 手眼标定、RGB-D 感知、LLM 配置领域逻辑
│   │   └── repositories/        # PostgreSQL 数据访问层
│   └── tests/                   # 单元测试（含底盘运动学与共享总线分区安全测试）
├── frontend/
│   └── src/
│       ├── views/               # HomeView / BaseView / AgentView / CalibrationView / SettingsView
│       ├── components/          # AppHeader / RobotViewer / BaseSettingsPanel / CameraPanel 等
│       └── composables/         # useBaseControl / useRobotStatus / useRobotWs / useTeachMode 等
├── config/
│   ├── config.yaml              # 服务端基础配置
│   └── base.yaml                # 底盘轮毂 ID、极性、运动学、安全限幅与前置相机配置
├── deploy/
│   ├── docker-compose.postgres.yml
│   ├── sql/init_pg16.sql
│   └── so101-lekiwi-vlm.service # systemd 托管服务模板
├── docs/                        # 标定板 PDF 与技术文档
├── .env.example                 # 环境变量模板
└── README.md
```

---

## 快速部署

推荐使用 **uv** 管理 Python 环境（Python 3.12+）、**nvm** 管理 Node.js 环境（Node 22+）。

### 1. 克隆仓库并准备环境变量

```bash
git clone https://github.com/ljh-sys/SO-101-LeKiwi-VLM.git
cd SO-101-LeKiwi-VLM
cp .env.example .env
```

编辑 `.env`，填写 PostgreSQL 连接串与随机密钥（如使用本地 Docker 启动 PostgreSQL，可执行 `deploy/docker-compose.postgres.yml`）：

```env
SO101_DATABASE_URL=postgresql://so101_vlm:<your_password>@127.0.0.1:5432/so101_vlm
SO101_AUTH_SECRET=<32位以上随机十六进制字符串>
SO101_NO_AUTH=1
SO101_DEFAULT_USER=admin
```

### 2. 安装后端依赖（uv）

```bash
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -e "./backend[dev]"
```

如需运行 GStreamer 零拷贝 MJPEG 视频流，请确认宿主机已安装 `gstreamer1.0-tools` 与 `gstreamer1.0-plugins-good`。

### 3. 构建前端产物（nvm + Node 22）

```bash
cd frontend
npm ci
npm run build
cd ..
```

### 4. 启动服务

**前台运行：**

```bash
.venv/bin/python -m uvicorn so101.main:app --app-dir backend/src --host 0.0.0.0 --port 8000
```

**systemd 后台常驻托管：**

按实际部署路径修改 `deploy/so101-lekiwi-vlm.service` 后安装启用：

```bash
sudo cp deploy/so101-lekiwi-vlm.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now so101-lekiwi-vlm.service
```

启动后在浏览器访问 `http://<设备IP>:8000/` 即可进入控制台。

---

## 页面与操作说明

| 导航栏 | 路径 | 核心功能 |
| --- | --- | --- |
| **主页** | `/` | 三维机械臂数字孪生、实时关节遥测、示教模式与点位录制回放 |
| **底盘** | `/base` | 前置 RGB 实时 FPV 视野、全向移动与转向控制、三轮遥测、共享总线调试、移动端横屏全屏与悬浮智能体球 |
| **智能体** | `/agent` | 自然语言指令输入、VLM 视觉闭环规划与真机执行过程追踪 |
| **标定** | `/calibration` | 硬件限位自动对齐、6-DoF 手眼标定与末端夹爪标定 |
| **设置** | `/settings` | 机械臂串口、底盘配置（轮毂 ID/极性/限幅/看门狗/相机旋转）、腕部相机与大模型接入 |

### 底盘快捷键（桌面端）

- `W / S`：前进 / 后退
- `A / D`：左横移 / 右横移
- `Q / E`：原地逆时针 / 顺时针旋转
- `Space`：立即刹停

---

## 底盘核心接口一览

- `GET /api/base/status`：查询底盘连接状态、三轮遥测、目标/实测速度与安全告警
- `POST /api/base/connect` / `POST /api/base/disconnect`：连接或断开共享串口总线
- `POST /api/base/velocity` / `POST /api/base/stop`：下发机体速度 `(vx, vy, omega)` 或立即刹停
- `POST /api/base/estop` / `POST /api/base/estop/clear` / `POST /api/base/torque`：急停锁定、解除与三轮力矩开关
- `GET / PUT /api/base/config`：读取与持久化 `config/base.yaml`
- `GET /api/base/camera/info` / `POST /api/base/camera/auto-wb`：探测前置 RGB 相机并恢复 V4L2 自动白平衡与曝光
- `GET /api/base/debug/scan`、`POST /api/base/debug/init-wheels`、`POST /api/base/debug/test-wheel`、`POST /api/base/debug/assign-id`：共享总线扫描与轮毂调试（内置 `#1~#6` 保护）
- `WS /ws/base`：低延迟底盘控制指令与 15 Hz 状态推送通道

---

## 运行单元测试

```bash
cd backend
../.venv/bin/pytest -q tests/unit/test_lekiwi_base.py
```

---

## 开源协议

本项目基于 [LICENSE](./LICENSE) 协议开源。
