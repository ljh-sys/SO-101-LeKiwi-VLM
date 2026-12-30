"""LeKiwi 三轮 120° 全向轮正/逆运动学解算。"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

STEPS_PER_REV = 4096.0


@dataclass(frozen=True)
class Omni3Kinematics:
    wheel_radius_m: float = 0.05
    base_radius_m: float = 0.125
    angles_deg: tuple[float, float, float] = (240.0, 0.0, 120.0)
    angle_offset_deg: float = -90.0
    signs: tuple[int, int, int] = (1, 1, 1)

    def _jacobian(self) -> np.ndarray:
        angles_rad = np.radians(np.array(self.angles_deg, dtype=np.float64) + self.angle_offset_deg)
        m = np.column_stack(
            [
                np.cos(angles_rad),
                np.sin(angles_rad),
                np.full(3, self.base_radius_m, dtype=np.float64),
            ]
        )
        return m / self.wheel_radius_m

    def body_to_wheel_raw(
        self,
        vx_mps: float,
        vy_mps: float,
        omega_radps: float,
        max_raw_speed: int = 3000,
    ) -> tuple[int, int, int]:
        """机体速度 (vx, vy, omega) -> 三轮有符号 steps/s（含同比例饱和限幅）。"""
        j = self._jacobian()
        body = np.array([vx_mps, vy_mps, omega_radps], dtype=np.float64)
        wheel_radps = j @ body
        raw = wheel_radps * (STEPS_PER_REV / (2.0 * math.pi))
        raw = raw * np.array(self.signs, dtype=np.float64)

        peak = float(np.max(np.abs(raw)))
        if peak > max_raw_speed and peak > 0:
            raw = raw * (max_raw_speed / peak)

        return (int(round(raw[0])), int(round(raw[1])), int(round(raw[2])))

    def wheel_raw_to_body(self, raw_speeds: tuple[int, int, int]) -> tuple[float, float, float]:
        """三轮实测 steps/s -> 机体实测速度 (vx, vy, omega)。"""
        raw = np.array(raw_speeds, dtype=np.float64) * np.array(self.signs, dtype=np.float64)
        wheel_radps = raw * ((2.0 * math.pi) / STEPS_PER_REV)
        j_inv = np.linalg.pinv(self._jacobian())
        body = j_inv @ wheel_radps
        return (float(body[0]), float(body[1]), float(body[2]))
