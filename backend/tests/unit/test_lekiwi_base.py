"""LeKiwi 底盘独立模块与共享串口总线分区安全测试。"""
from __future__ import annotations

import pytest

from so101.base.config import BaseConfig
from so101.base.controller import BaseController
from so101.base.kinematics import Omni3Kinematics
from so101.hardware.servo_bus import ServoBus, ServoError, decode_signed_speed, encode_signed_speed


class FakeSharedBus:
    def __init__(self, online_ids: list[int] | None = None) -> None:
        self.is_open = True
        self.online_ids = list(online_ids or [1, 2, 3, 4, 5, 6, 7, 8, 9])
        self.speed_writes: list[dict[int, int]] = []
        self.torque_writes: list[tuple[list[int], bool]] = []
        self.accel_writes: list[tuple[list[int], int]] = []
        self.wheel_mode_calls: list[int] = []

    def sync_write_wheel_speeds(self, speeds: dict[int, int]) -> None:
        self.speed_writes.append(dict(speeds))

    def sync_set_torque(self, ids: list[int], enable: bool) -> None:
        self.torque_writes.append((list(ids), bool(enable)))

    def sync_set_acceleration(self, ids: list[int], accel: int) -> None:
        self.accel_writes.append((list(ids), int(accel)))

    def read_wheel_status(self, sid: int, *, include_mode: bool = False) -> dict:
        return {
            "id": sid,
            "online": sid in self.online_ids,
            "present_speed": 0,
            "load_percent": 0.0,
            "voltage_v": 12.0,
            "temperature_c": 35,
            "operating_mode": 1 if sid >= 7 else 0,
            "error": None,
        }

    def configure_wheel_mode(self, sid: int, *, acceleration: int = 50, allow_arm_ids: bool = False) -> None:
        if 1 <= sid <= 6 and not allow_arm_ids:
            raise ServoError("arm id protected")
        self.wheel_mode_calls.append(sid)

    def read_operating_mode(self, sid: int) -> int:
        return 1 if sid >= 7 else 0

    def scan(self, start: int = 1, end: int = 20) -> list[int]:
        return [i for i in self.online_ids if start <= i <= end]


def test_signed_speed_sign_magnitude_roundtrip() -> None:
    assert encode_signed_speed(0) == 0
    assert decode_signed_speed(encode_signed_speed(1234)) == 1234
    neg = encode_signed_speed(-1234)
    assert neg == (0x8000 | 1234)
    assert decode_signed_speed(neg) == -1234


def test_omni3_kinematics_axes_and_saturation() -> None:
    kin = Omni3Kinematics()
    l, b, r = kin.body_to_wheel_raw(0.25, 0.0, 0.0)
    assert abs(b) <= 1
    assert abs(l + r) <= 1
    assert abs(l) > 500
    rl, rb, rr = kin.body_to_wheel_raw(0.0, 0.0, 1.0)
    assert rl == rb == rr and rl > 500
    vx, vy, om = kin.wheel_raw_to_body((l, b, r))
    assert abs(vx - 0.25) < 0.01
    assert abs(vy) < 0.01
    assert abs(om) < 0.02
    sl, sb, sr = kin.body_to_wheel_raw(5.0, 0.0, 0.0, max_raw_speed=3000)
    assert max(abs(sl), abs(sb), abs(sr)) <= 3000


def test_controller_watchdog_estop_and_idle_quiet() -> None:
    bus = FakeSharedBus()
    cfg = BaseConfig()
    ctrl = BaseController(config=cfg, bus_getter=lambda: bus, serial_info_getter=lambda: ("/dev/ttyACM0", 1_000_000))

    ctrl.step_once(0.025, now=1.0)
    ctrl.step_once(0.025, now=1.025)
    ctrl.step_once(0.025, now=1.050)
    assert len(bus.speed_writes) == 1
    assert bus.speed_writes[-1] == {7: 0, 8: 0, 9: 0}

    ctrl.set_velocity(0.3, 0.0, 0.0)
    t = ctrl._last_cmd_ts
    raw_active = ctrl.step_once(0.05, now=t + 0.05)
    assert any(v != 0 for v in raw_active)

    for i in range(25):
        ctrl.step_once(0.05, now=t + 0.50 + i * 0.05)
    assert ctrl.status()["watchdog_triggered"] is True
    assert ctrl.status()["commanded"]["raw"] == [0, 0, 0]

    ctrl.trigger_estop()
    assert ctrl.status()["estop"] is True
    with pytest.raises(RuntimeError):
        ctrl.set_velocity(0.2, 0.0, 0.0)
    ctrl.clear_estop()
    assert ctrl.status()["estop"] is False


def test_arm_ids_strictly_protected_from_wheel_ops() -> None:
    bus = FakeSharedBus()
    ctrl = BaseController(config=BaseConfig(), bus_getter=lambda: bus, serial_info_getter=lambda: ("/dev/ttyACM0", 1_000_000))

    with pytest.raises(RuntimeError):
        ctrl.test_wheel(1, 300, 200)
    with pytest.raises(RuntimeError):
        ctrl.test_wheel(6, 300, 200)

    res = ctrl.init_wheel_mode([1, 7])
    assert res["ok"] is False
    assert res["results"][0]["ok"] is False
    assert res["results"][1]["ok"] is True

    dummy = object.__new__(ServoBus)
    with pytest.raises(ServoError):
        dummy.configure_wheel_mode(3)
    with pytest.raises(ServoError):
        dummy.assign_single_motor_id(6)
