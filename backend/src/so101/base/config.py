"""底盘独立 YAML 配置文件管理（config/base.yaml）。"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_BASE_CONFIG_PATH = PROJECT_ROOT / "config" / "base.yaml"


class BaseSerialSettings(BaseModel):
    port: str = "/dev/ttyACM0"
    baud: int = 1_000_000
    auto_connect: bool = True


class WheelSettings(BaseModel):
    left_id: int = Field(7, ge=7, le=253)
    back_id: int = Field(8, ge=7, le=253)
    right_id: int = Field(9, ge=7, le=253)
    left_invert: bool = False
    back_invert: bool = False
    right_invert: bool = False

    def ids(self) -> tuple[int, int, int]:
        return (self.left_id, self.back_id, self.right_id)

    def signs(self) -> tuple[int, int, int]:
        return (
            -1 if self.left_invert else 1,
            -1 if self.back_invert else 1,
            -1 if self.right_invert else 1,
        )


class KinematicsSettings(BaseModel):
    wheel_radius_m: float = Field(0.05, gt=0.005, le=0.5)
    base_radius_m: float = Field(0.125, gt=0.02, le=1.0)
    angles_deg: list[float] = Field(default_factory=lambda: [240.0, 0.0, 120.0])
    angle_offset_deg: float = -90.0


class SafetySettings(BaseModel):
    max_linear_vel: float = Field(0.5, gt=0.02, le=2.0)
    max_angular_vel: float = Field(2.0, gt=0.1, le=8.0)
    max_raw_speed: int = Field(3000, ge=200, le=4000)
    acceleration: int = Field(50, ge=0, le=254)
    linear_ramp_mps2: float = Field(1.4, gt=0.1, le=10.0)
    angular_ramp_radps2: float = Field(5.0, gt=0.2, le=25.0)
    watchdog_timeout_ms: int = Field(350, ge=100, le=3000)


class BaseCameraSettings(BaseModel):
    device: str = ""
    name_hint: str = "JYU2C-2083"
    width: int = Field(640, ge=160, le=1920)
    height: int = Field(480, ge=120, le=1080)
    fps: int = Field(30, ge=5, le=60)
    rotate: int = Field(0, ge=0, le=270)


class BaseConfig(BaseModel):
    serial: BaseSerialSettings = Field(default_factory=BaseSerialSettings)
    wheels: WheelSettings = Field(default_factory=WheelSettings)
    kinematics: KinematicsSettings = Field(default_factory=KinematicsSettings)
    safety: SafetySettings = Field(default_factory=SafetySettings)
    camera: BaseCameraSettings = Field(default_factory=BaseCameraSettings)


def load_base_config(path: Path = DEFAULT_BASE_CONFIG_PATH) -> BaseConfig:
    if not path.exists():
        cfg = BaseConfig()
        save_base_config(cfg, path)
        return cfg
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    # 兼容独立版 base.yaml 中的多余字段（如 app / jpeg_quality / auto_takeover）
    raw.pop("app", None)
    if isinstance(raw.get("camera"), dict):
        raw["camera"].pop("jpeg_quality", None)
        raw["camera"].pop("auto_takeover", None)
    return BaseConfig.model_validate(raw)


def save_base_config(cfg: BaseConfig, path: Path = DEFAULT_BASE_CONFIG_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".yaml.tmp")
    tmp.write_text(
        yaml.safe_dump(cfg.model_dump(), sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    tmp.replace(path)
