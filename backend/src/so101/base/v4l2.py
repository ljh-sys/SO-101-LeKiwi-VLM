"""底盘前置 RGB 相机设备解析与 V4L2 自动白平衡/曝光恢复。"""
from __future__ import annotations

import fcntl
import glob
import os
import struct
from pathlib import Path

from so101.base.config import BaseCameraSettings

_VIDIOC_S_CTRL = 0xC008561C
# white_balance_automatic=1, power_line_frequency=1(50Hz), auto_exposure=3(Aperture Priority), focus_automatic_continuous=1
_V4L2_AUTO_CTRLS = (
    (0x0098090C, 1),
    (0x00980918, 1),
    (0x009A0901, 3),
    (0x009A090C, 1),
)


def list_rgb_cameras() -> list[dict[str, str]]:
    devices: list[dict[str, str]] = []
    for sys_dir in sorted(glob.glob("/sys/class/video4linux/video*")):
        p = Path(sys_dir)
        dev = f"/dev/{p.name}"
        try:
            idx_txt = (p / "index").read_text(encoding="utf-8").strip()
        except Exception:
            idx_txt = "0"
        if idx_txt != "0":
            continue
        try:
            name = (p / "name").read_text(encoding="utf-8").strip()
        except Exception:
            name = p.name
        upper = name.upper()
        is_rgb = ("JYU2C" in upper) or ("RGB" in upper) or ("WEB CAM" in upper)
        devices.append({"device": dev, "name": name, "recommended": "true" if is_rgb else "false"})
    return devices


def resolve_rgb_camera(cfg: BaseCameraSettings) -> dict[str, str | int | None]:
    cams = list_rgb_cameras()
    dev: str | None = None
    name: str = ""
    if cfg.device and os.path.exists(cfg.device):
        dev = cfg.device
        for c in cams:
            if c["device"] == dev:
                name = c["name"]
                break
    if dev is None:
        hint = (cfg.name_hint or "").strip().lower()
        if hint:
            for c in cams:
                if hint in c["name"].lower():
                    dev = c["device"]
                    name = c["name"]
                    break
    if dev is None:
        for c in cams:
            if c["recommended"] == "true":
                dev = c["device"]
                name = c["name"]
                break
    if dev is None and cams:
        dev = cams[0]["device"]
        name = cams[0]["name"]
    return {
        "device": dev,
        "name": name,
        "width": cfg.width,
        "height": cfg.height,
        "fps": cfg.fps,
        "rotate": cfg.rotate,
        "cameras": cams,
    }


def restore_v4l2_auto_controls(dev: str) -> bool:
    """恢复 RGB 相机自动白平衡/自动曝光/50Hz 防闪烁，消除偏绿偏黄。"""
    if not dev or not os.path.exists(dev):
        return False
    try:
        fd = os.open(dev, os.O_RDWR | os.O_NONBLOCK)
    except OSError:
        return False
    applied = 0
    try:
        for cid, val in _V4L2_AUTO_CTRLS:
            buf = bytearray(8)
            struct.pack_into("<Ii", buf, 0, cid, val)
            try:
                fcntl.ioctl(fd, _VIDIOC_S_CTRL, buf, True)
                applied += 1
            except OSError:
                pass
    finally:
        os.close(fd)
    return applied > 0
