"""LeKiwi 三轮全向底盘控制器（共享 ArmRuntime 串口总线，独立 40Hz 斜坡/看门狗/急停闭环）。"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import asdict, dataclass
from typing import Any, Callable

from so101.base.config import BaseConfig, DEFAULT_BASE_CONFIG_PATH, load_base_config, save_base_config
from so101.base.kinematics import Omni3Kinematics
from so101.hardware.servo_bus import ARM_PROTECTED_IDS, ServoBus, ServoError

logger = logging.getLogger(__name__)


def _step_toward(cur: float, target: float, max_delta: float) -> float:
    if target > cur:
        return min(target, cur + max_delta)
    return max(target, cur - max_delta)


@dataclass
class WheelTelemetry:
    id: int
    name: str
    online: bool = False
    present_speed: int = 0
    load_percent: float = 0.0
    voltage_v: float | None = None
    temperature_c: int | None = None
    operating_mode: int | None = None
    error: str | None = None


class BaseController:
    """独立底盘运动控制状态机：共享串口总线，空闲静默不抢占机械臂带宽，急停联动保护。"""

    def __init__(
        self,
        config: BaseConfig | None = None,
        bus_getter: Callable[[], ServoBus | None] | None = None,
        serial_info_getter: Callable[[], tuple[str | None, int | None]] | None = None,
    ) -> None:
        self._cfg = config or load_base_config()
        self._bus_getter = bus_getter
        self._serial_info_getter = serial_info_getter
        self._lock = threading.RLock()

        self._last_error: str | None = None
        self._target_vx = 0.0
        self._target_vy = 0.0
        self._target_omega = 0.0

        self._cmd_vx = 0.0
        self._cmd_vy = 0.0
        self._cmd_omega = 0.0
        self._cmd_raw: tuple[int, int, int] = (0, 0, 0)
        self._last_sent_raw: tuple[int, int, int] | None = None
        self._last_write_ts: float = 0.0
        self._force_send: bool = False

        self._actual_vx = 0.0
        self._actual_vy = 0.0
        self._actual_omega = 0.0

        self._last_cmd_ts = 0.0
        self._pulse_until = 0.0
        self._estop = False
        self._torque_enabled = True
        self._watchdog_triggered = False

        self._wheels: list[WheelTelemetry] = self._blank_wheels()
        self._stop_evt = threading.Event()
        self._thread: threading.Thread | None = None

    def _get_bus(self) -> ServoBus | None:
        if self._bus_getter is not None:
            bus = self._bus_getter()
            return bus if (bus is not None and bus.is_open) else None
        from so101.hardware.runtime import runtime

        return runtime.get_bus()

    def _get_serial_info(self) -> tuple[str | None, int | None]:
        if self._serial_info_getter is not None:
            return self._serial_info_getter()
        from so101.hardware.runtime import runtime

        return runtime.serial_info()

    def wheel_ids(self) -> tuple[int, int, int]:
        with self._lock:
            return self._cfg.wheels.ids()

    def _blank_wheels(self) -> list[WheelTelemetry]:
        ids = self._cfg.wheels.ids()
        return [
            WheelTelemetry(id=ids[0], name="左轮"),
            WheelTelemetry(id=ids[1], name="后轮"),
            WheelTelemetry(id=ids[2], name="右轮"),
        ]

    def _kinematics(self) -> Omni3Kinematics:
        k = self._cfg.kinematics
        angles = tuple(k.angles_deg[:3]) if len(k.angles_deg) >= 3 else (240.0, 0.0, 120.0)
        return Omni3Kinematics(
            wheel_radius_m=k.wheel_radius_m,
            base_radius_m=k.base_radius_m,
            angles_deg=(float(angles[0]), float(angles[1]), float(angles[2])),
            angle_offset_deg=k.angle_offset_deg,
            signs=self._cfg.wheels.signs(),
        )

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_evt.clear()
        self._thread = threading.Thread(target=self._control_loop, name="lekiwi-base-ctrl", daemon=True)
        self._thread.start()

    def shutdown(self) -> None:
        self._stop_evt.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        bus = self._get_bus()
        if bus is not None:
            self.on_bus_closing(bus)

    def on_bus_opened(self, bus: ServoBus, detected_extra_ids: list[int]) -> None:
        """串口打开回调：仅对检测到的轮毂舵机下发加速度并立即清零转速，防止上电飞车。"""
        with self._lock:
            wids = [sid for sid in self._cfg.wheels.ids() if sid in detected_extra_ids]
            self._target_vx = self._target_vy = self._target_omega = 0.0
            self._cmd_vx = self._cmd_vy = self._cmd_omega = 0.0
            self._cmd_raw = (0, 0, 0)
            self._last_sent_raw = None
            self._pulse_until = 0.0
            self._watchdog_triggered = False
            self._last_error = None
            self._wheels = self._blank_wheels()
            if wids:
                try:
                    bus.sync_set_acceleration(wids, self._cfg.safety.acceleration)
                    bus.sync_write_wheel_speeds({sid: 0 for sid in wids})
                    self._last_sent_raw = (0, 0, 0)
                    self._last_write_ts = time.monotonic()
                except Exception as exc:
                    self._last_error = f"轮毂初始化清零失败: {exc}"
                try:
                    self._poll_wheels_locked(bus, include_mode=True)
                except Exception:
                    pass

    def on_bus_closing(self, bus: ServoBus) -> None:
        """串口关闭前安全停转三轮。"""
        with self._lock:
            self._target_vx = self._target_vy = self._target_omega = 0.0
            self._cmd_vx = self._cmd_vy = self._cmd_omega = 0.0
            self._cmd_raw = (0, 0, 0)
            self._last_sent_raw = None
            self._pulse_until = 0.0
            self._actual_vx = self._actual_vy = self._actual_omega = 0.0
            self._wheels = self._blank_wheels()
            if bus.is_open:
                try:
                    ids = self._cfg.wheels.ids()
                    bus.sync_write_wheel_speeds({ids[0]: 0, ids[1]: 0, ids[2]: 0})
                except Exception:
                    pass

    @property
    def config(self) -> BaseConfig:
        with self._lock:
            return self._cfg

    def update_config(self, new_cfg: BaseConfig) -> BaseConfig:
        with self._lock:
            acc_changed = new_cfg.safety.acceleration != self._cfg.safety.acceleration
            self._cfg = new_cfg
            save_base_config(new_cfg, DEFAULT_BASE_CONFIG_PATH)
            self._wheels = self._blank_wheels()
            bus = self._get_bus()
            if bus is not None and acc_changed:
                try:
                    bus.sync_set_acceleration(list(self._cfg.wheels.ids()), self._cfg.safety.acceleration)
                except Exception:
                    pass
            return self._cfg

    def set_velocity(self, vx: float, vy: float, omega: float) -> dict[str, Any]:
        with self._lock:
            if self._estop:
                raise RuntimeError("底盘处于急停锁定状态，请先解除急停")
            if not self._torque_enabled:
                self.set_torque(True)
            max_lin = self._cfg.safety.max_linear_vel
            max_ang = self._cfg.safety.max_angular_vel
            self._target_vx = max(-max_lin, min(max_lin, float(vx)))
            self._target_vy = max(-max_lin, min(max_lin, float(vy)))
            self._target_omega = max(-max_ang, min(max_ang, float(omega)))
            self._last_cmd_ts = time.monotonic()
            self._pulse_until = 0.0
            self._watchdog_triggered = False
            self._force_send = True
            return self.status()

    def pulse(self, vx: float, vy: float, omega: float, duration_ms: int = 300) -> dict[str, Any]:
        with self._lock:
            if self._estop:
                raise RuntimeError("底盘处于急停锁定状态，请先解除急停")
            if not self._torque_enabled:
                self.set_torque(True)
            dur_s = max(0.05, min(2.0, duration_ms / 1000.0))
            max_lin = self._cfg.safety.max_linear_vel
            max_ang = self._cfg.safety.max_angular_vel
            self._target_vx = max(-max_lin, min(max_lin, float(vx)))
            self._target_vy = max(-max_lin, min(max_lin, float(vy)))
            self._target_omega = max(-max_ang, min(max_ang, float(omega)))
            now = time.monotonic()
            self._last_cmd_ts = now
            self._pulse_until = now + dur_s
            self._watchdog_triggered = False
            self._force_send = True
            return self.status()

    def stop(self) -> dict[str, Any]:
        with self._lock:
            self._target_vx = self._target_vy = self._target_omega = 0.0
            self._cmd_vx = self._cmd_vy = self._cmd_omega = 0.0
            self._cmd_raw = (0, 0, 0)
            self._pulse_until = 0.0
            self._force_send = True
            bus = self._get_bus()
            if bus is not None:
                ids = self._cfg.wheels.ids()
                try:
                    bus.sync_write_wheel_speeds({ids[0]: 0, ids[1]: 0, ids[2]: 0})
                    self._last_sent_raw = (0, 0, 0)
                    self._last_write_ts = time.monotonic()
                    self._force_send = False
                except Exception as exc:
                    self._last_error = f"刹车写入失败: {exc}"
            return self.status()

    def trigger_estop(self) -> dict[str, Any]:
        with self._lock:
            self._estop = True
            self._target_vx = self._target_vy = self._target_omega = 0.0
            self._cmd_vx = self._cmd_vy = self._cmd_omega = 0.0
            self._cmd_raw = (0, 0, 0)
            self._pulse_until = 0.0
            bus = self._get_bus()
            if bus is not None:
                ids = list(self._cfg.wheels.ids())
                try:
                    bus.sync_write_wheel_speeds({sid: 0 for sid in ids})
                    bus.sync_set_torque(ids, False)
                    self._torque_enabled = False
                    self._last_sent_raw = (0, 0, 0)
                    self._last_write_ts = time.monotonic()
                except Exception as exc:
                    self._last_error = f"急停写入失败: {exc}"
            return self.status()

    def clear_estop(self) -> dict[str, Any]:
        with self._lock:
            self._estop = False
            self._watchdog_triggered = False
            bus = self._get_bus()
            if bus is not None:
                ids = list(self._cfg.wheels.ids())
                try:
                    bus.sync_write_wheel_speeds({sid: 0 for sid in ids})
                    bus.sync_set_torque(ids, True)
                    self._torque_enabled = True
                    self._last_sent_raw = (0, 0, 0)
                    self._last_write_ts = time.monotonic()
                except Exception as exc:
                    self._last_error = f"恢复力矩失败: {exc}"
            return self.status()

    def set_torque(self, enable: bool) -> dict[str, Any]:
        with self._lock:
            if enable and self._estop:
                raise RuntimeError("底盘处于急停状态，请先解除急停")
            self._torque_enabled = bool(enable)
            if not enable:
                self._target_vx = self._target_vy = self._target_omega = 0.0
                self._cmd_vx = self._cmd_vy = self._cmd_omega = 0.0
                self._cmd_raw = (0, 0, 0)
            bus = self._get_bus()
            if bus is not None:
                ids = list(self._cfg.wheels.ids())
                try:
                    if not enable:
                        bus.sync_write_wheel_speeds({sid: 0 for sid in ids})
                        self._last_sent_raw = (0, 0, 0)
                    bus.sync_set_torque(ids, bool(enable))
                except Exception as exc:
                    self._last_error = f"力矩设置失败: {exc}"
            return self.status()

    def scan_bus(self, start_id: int = 1, end_id: int = 20) -> list[dict[str, Any]]:
        bus = self._get_bus()
        if bus is None:
            raise RuntimeError("串口未连接，请先连接串口")
        wids = set(self.wheel_ids())
        found = bus.scan(start_id, end_id)
        rows: list[dict[str, Any]] = []
        for sid in found:
            info = bus.read_wheel_status(sid, include_mode=True)
            role = "arm" if sid in ARM_PROTECTED_IDS else ("wheel" if sid in wids else "other")
            info["role"] = role
            rows.append(info)
        return rows

    def init_wheel_mode(self, ids: list[int] | None = None) -> dict[str, Any]:
        bus = self._get_bus()
        if bus is None:
            raise RuntimeError("串口未连接，请先连接串口")
        target_ids = ids if ids else list(self.wheel_ids())
        results: list[dict[str, Any]] = []
        with self._lock:
            self.stop()
            for sid in target_ids:
                try:
                    bus.configure_wheel_mode(sid, acceleration=self._cfg.safety.acceleration, allow_arm_ids=False)
                    mode = bus.read_operating_mode(sid)
                    results.append({"id": int(sid), "ok": True, "operating_mode": mode})
                except ServoError as exc:
                    results.append({"id": int(sid), "ok": False, "error": str(exc)})
            self._poll_wheels_locked(bus, include_mode=True)
        return {"ok": all(r["ok"] for r in results), "results": results}

    def test_wheel(self, sid: int, raw_speed: int, duration_ms: int = 500) -> dict[str, Any]:
        sid_int = int(sid)
        if sid_int in ARM_PROTECTED_IDS:
            raise RuntimeError(f"安全拦截：ID #{sid_int} 属于机械臂关节 (1~6)，禁止轮毂点动测试")
        bus = self._get_bus()
        if bus is None:
            raise RuntimeError("串口未连接，请先连接串口")
        clamped_spd = max(-self._cfg.safety.max_raw_speed, min(self._cfg.safety.max_raw_speed, int(raw_speed)))
        dur_s = max(0.08, min(2.0, duration_ms / 1000.0))
        with self._lock:
            if self._estop:
                raise RuntimeError("底盘处于急停锁定状态，请先解除急停")
            self.stop()
            try:
                bus.sync_set_torque([sid_int], True)
                bus.sync_write_wheel_speeds({sid_int: clamped_spd})
                time.sleep(dur_s)
            finally:
                try:
                    bus.sync_write_wheel_speeds({sid_int: 0})
                except Exception:
                    pass
            self._last_sent_raw = (0, 0, 0)
        return {"ok": True, "id": sid_int, "raw_speed": clamped_spd, "duration_ms": int(dur_s * 1000)}

    def assign_single_motor_id(self, target_id: int) -> dict[str, Any]:
        bus = self._get_bus()
        if bus is None:
            raise RuntimeError("串口未连接，请先连接串口")
        with self._lock:
            self.stop()
            return bus.assign_single_motor_id(target_id)

    def _poll_wheels_locked(self, bus: ServoBus, *, include_mode: bool = False) -> None:
        ids = self._cfg.wheels.ids()
        names = ("左轮", "后轮", "右轮")
        polled: list[WheelTelemetry] = []
        raw_measured: list[int] = []
        for idx, sid in enumerate(ids):
            prev_mode = self._wheels[idx].operating_mode if idx < len(self._wheels) else None
            st = bus.read_wheel_status(sid, include_mode=include_mode or prev_mode is None)
            wt = WheelTelemetry(
                id=sid,
                name=names[idx],
                online=bool(st["online"]),
                present_speed=int(st["present_speed"]),
                load_percent=float(st["load_percent"]),
                voltage_v=st["voltage_v"],
                temperature_c=st["temperature_c"],
                operating_mode=st["operating_mode"] if st["operating_mode"] is not None else prev_mode,
                error=st["error"],
            )
            polled.append(wt)
            raw_measured.append(wt.present_speed if wt.online else 0)
        self._wheels = polled
        kin = self._kinematics()
        vx, vy, omega = kin.wheel_raw_to_body((raw_measured[0], raw_measured[1], raw_measured[2]))
        self._actual_vx = round(vx, 3)
        self._actual_vy = round(vy, 3)
        self._actual_omega = round(omega, 3)

    def step_once(self, dt: float = 0.025, now: float | None = None) -> tuple[int, int, int]:
        """单步控制：看门狗 -> 斜坡限速 -> 全向解算 -> 空闲静默总线写入。"""
        t_now = time.monotonic() if now is None else now
        with self._lock:
            timeout_s = self._cfg.safety.watchdog_timeout_ms / 1000.0
            is_moving = any(abs(v) > 1e-4 for v in (self._target_vx, self._target_vy, self._target_omega))

            if self._pulse_until > 0.0 and t_now >= self._pulse_until:
                self._target_vx = self._target_vy = self._target_omega = 0.0
                self._pulse_until = 0.0
            elif self._pulse_until == 0.0 and is_moving and (t_now - self._last_cmd_ts) > timeout_s:
                self._target_vx = self._target_vy = self._target_omega = 0.0
                self._watchdog_triggered = True

            if self._estop or not self._torque_enabled:
                self._cmd_vx = self._cmd_vy = self._cmd_omega = 0.0
            else:
                dv = self._cfg.safety.linear_ramp_mps2 * dt
                dw = self._cfg.safety.angular_ramp_radps2 * dt
                self._cmd_vx = _step_toward(self._cmd_vx, self._target_vx, dv)
                self._cmd_vy = _step_toward(self._cmd_vy, self._target_vy, dv)
                self._cmd_omega = _step_toward(self._cmd_omega, self._target_omega, dw)

            kin = self._kinematics()
            raw = kin.body_to_wheel_raw(
                self._cmd_vx,
                self._cmd_vy,
                self._cmd_omega,
                max_raw_speed=self._cfg.safety.max_raw_speed,
            )
            self._cmd_raw = raw

            bus = self._get_bus()
            if bus is not None:
                is_nonzero = raw != (0, 0, 0)
                changed = raw != self._last_sent_raw
                # 仅在运动中、状态跳变（如停转归零）或强制发送时写总线；完全静止时彻底静默，不争抢机械臂串口带宽
                if is_nonzero or changed or self._force_send:
                    ids = self._cfg.wheels.ids()
                    try:
                        bus.sync_write_wheel_speeds({ids[0]: raw[0], ids[1]: raw[1], ids[2]: raw[2]})
                        self._last_sent_raw = raw
                        self._last_write_ts = t_now
                        self._force_send = False
                    except Exception as exc:
                        self._last_error = f"串口写入失败: {exc}"
            else:
                self._last_sent_raw = None
            return raw

    def _control_loop(self) -> None:
        from so101.hardware.runtime import runtime as arm_runtime

        dt = 0.025
        last_poll = 0.0
        while not self._stop_evt.is_set():
            t0 = time.monotonic()
            raw = self.step_once(dt, t0)
            base_active = raw != (0, 0, 0) or any(
                abs(v) > 1e-4 for v in (self._target_vx, self._target_vy, self._target_omega)
            )
            if base_active:
                poll_interval = 0.20
            elif arm_runtime.is_motion_active:
                poll_interval = 1.00
            else:
                poll_interval = 0.40
            if t0 - last_poll >= poll_interval:
                last_poll = t0
                bus = self._get_bus()
                with self._lock:
                    if bus is not None:
                        try:
                            self._poll_wheels_locked(bus)
                        except Exception as exc:
                            self._last_error = str(exc)
                    else:
                        if any(w.online for w in self._wheels):
                            self._wheels = self._blank_wheels()
                            self._actual_vx = self._actual_vy = self._actual_omega = 0.0
            elapsed = time.monotonic() - t0
            if elapsed < dt:
                self._stop_evt.wait(dt - elapsed)

    def status(self) -> dict[str, Any]:
        with self._lock:
            bus = self._get_bus()
            connected = bus is not None
            port, baud = self._get_serial_info()
            temps = [w.temperature_c for w in self._wheels if w.online and w.temperature_c is not None]
            volts = [w.voltage_v for w in self._wheels if w.online and w.voltage_v is not None]
            alerts: list[str] = []
            level = "ok"
            if temps and max(temps) >= 65:
                alerts.append(f"轮毂电机温度偏高 ({max(temps)}°C)")
                level = "critical" if max(temps) >= 75 else "warn"
            if volts and min(volts) < 10.5:
                alerts.append(f"供电电压偏低 ({min(volts):.1f}V)")
                level = "critical" if min(volts) < 9.8 else ("warn" if level == "ok" else level)

            return {
                "connected": connected,
                "port": port or self._cfg.serial.port,
                "baud": baud or self._cfg.serial.baud,
                "error": self._last_error,
                "estop": self._estop,
                "torque_enabled": self._torque_enabled,
                "watchdog_triggered": self._watchdog_triggered,
                "target": {
                    "vx": round(self._target_vx, 3),
                    "vy": round(self._target_vy, 3),
                    "omega": round(self._target_omega, 3),
                },
                "commanded": {
                    "vx": round(self._cmd_vx, 3),
                    "vy": round(self._cmd_vy, 3),
                    "omega": round(self._cmd_omega, 3),
                    "raw": list(self._cmd_raw),
                },
                "actual": {
                    "vx": self._actual_vx,
                    "vy": self._actual_vy,
                    "omega": self._actual_omega,
                },
                "wheels": [asdict(w) for w in self._wheels],
                "health": {
                    "level": level,
                    "alerts": alerts,
                    "min_voltage": min(volts) if volts else None,
                    "max_temperature": max(temps) if temps else None,
                },
                "safety": self._cfg.safety.model_dump(),
            }


base_controller = BaseController()
