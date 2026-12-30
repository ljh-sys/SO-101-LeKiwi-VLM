"""LeKiwi 三轮全向底盘 API 与 WebSocket 路由（独立 /api/base/* 命名空间）。"""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from so101.base.config import BaseConfig
from so101.base.controller import base_controller
from so101.base.v4l2 import resolve_rgb_camera, restore_v4l2_auto_controls
from so101.core import config as so101_config
from so101.core.auth import AUTH_COOKIE_NAME, is_allowed_ws_origin, is_no_auth_enabled, verify_token_for_user
from so101.hardware.runtime import runtime
from so101.repositories import user_repo

router = APIRouter(tags=["base"])


class BaseConnectReq(BaseModel):
    port: str | None = None
    baud: int | None = None


class VelocityReq(BaseModel):
    vx: float = 0.0
    vy: float = 0.0
    omega: float = 0.0


class PulseReq(BaseModel):
    vx: float = 0.0
    vy: float = 0.0
    omega: float = 0.0
    duration_ms: int = Field(300, ge=50, le=2000)


class TorqueReq(BaseModel):
    enable: bool = True


class InitWheelsReq(BaseModel):
    ids: list[int] | None = None


class TestWheelReq(BaseModel):
    id: int = Field(..., ge=1, le=253)
    raw_speed: int = Field(..., ge=-4000, le=4000)
    duration_ms: int = Field(500, ge=80, le=2000)


class AssignIdReq(BaseModel):
    target_id: int = Field(..., ge=1, le=253)


class AutoWbReq(BaseModel):
    device: str | None = None


@router.get("/api/base/status")
def get_base_status() -> dict[str, Any]:
    return base_controller.status()


@router.post("/api/base/connect")
def connect_base(req: BaseConnectReq) -> dict[str, Any]:
    port = (req.port or base_controller.config.serial.port or "/dev/ttyACM0").strip()
    baud = int(req.baud or base_controller.config.serial.baud or 1_000_000)
    if not so101_config.SERIAL_PORT_RE.fullmatch(port):
        raise HTTPException(status_code=400, detail="只支持 /dev/ttyUSB*、/dev/ttyACM* 或 /dev/serial/by-id/*")
    try:
        runtime.open_serial(port, baud)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"串口连接失败: {exc}") from exc
    return base_controller.status()


@router.post("/api/base/disconnect")
def disconnect_base() -> dict[str, Any]:
    base_controller.stop()
    runtime.close_serial()
    return base_controller.status()


@router.post("/api/base/velocity")
def set_base_velocity(req: VelocityReq) -> dict[str, Any]:
    try:
        return base_controller.set_velocity(req.vx, req.vy, req.omega)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/api/base/pulse")
def pulse_base(req: PulseReq) -> dict[str, Any]:
    try:
        return base_controller.pulse(req.vx, req.vy, req.omega, req.duration_ms)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/api/base/stop")
def stop_base() -> dict[str, Any]:
    return base_controller.stop()


@router.post("/api/base/estop")
def estop_base() -> dict[str, Any]:
    return base_controller.trigger_estop()


@router.post("/api/base/estop/clear")
def clear_estop_base() -> dict[str, Any]:
    return base_controller.clear_estop()


@router.post("/api/base/torque")
def set_base_torque(req: TorqueReq) -> dict[str, Any]:
    try:
        return base_controller.set_torque(req.enable)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/api/base/config")
def get_base_config() -> dict[str, Any]:
    return base_controller.config.model_dump()


@router.put("/api/base/config")
def put_base_config(cfg: BaseConfig) -> dict[str, Any]:
    updated = base_controller.update_config(cfg)
    return updated.model_dump()


@router.get("/api/base/camera/info")
def get_base_camera_info() -> dict[str, Any]:
    info = resolve_rgb_camera(base_controller.config.camera)
    dev = info.get("device")
    if isinstance(dev, str) and dev:
        restore_v4l2_auto_controls(dev)
    return info


@router.post("/api/base/camera/auto-wb")
def reset_base_camera_wb(req: AutoWbReq | None = None) -> dict[str, Any]:
    info = resolve_rgb_camera(base_controller.config.camera)
    dev = (req.device if req and req.device else info.get("device")) or ""
    if not isinstance(dev, str) or not dev:
        raise HTTPException(status_code=404, detail="未检测到可用的底盘 RGB 相机")
    ok = restore_v4l2_auto_controls(dev)
    return {"ok": ok, "device": dev}


@router.get("/api/base/debug/scan")
def debug_scan_bus() -> dict[str, Any]:
    try:
        servos = base_controller.scan_bus(1, 20)
        return {"ok": True, "servos": servos}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/base/debug/init-wheels")
def debug_init_wheels(req: InitWheelsReq | None = None) -> dict[str, Any]:
    try:
        return base_controller.init_wheel_mode(req.ids if req else None)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/base/debug/test-wheel")
def debug_test_wheel(req: TestWheelReq) -> dict[str, Any]:
    try:
        return base_controller.test_wheel(req.id, req.raw_speed, req.duration_ms)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/base/debug/assign-id")
def debug_assign_id(req: AssignIdReq) -> dict[str, Any]:
    try:
        return base_controller.assign_single_motor_id(req.target_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.websocket("/ws/base")
async def ws_base_control(ws: WebSocket) -> None:
    if not is_allowed_ws_origin(ws.headers):
        await ws.close(code=4403)
        return
    if not is_no_auth_enabled():
        token = (ws.cookies.get(AUTH_COOKIE_NAME) or "").strip()
        _, user = verify_token_for_user(token, user_repo, use_cache=True)
        if user is None:
            await ws.close(code=4401)
            return

    await ws.accept()
    stop_evt = asyncio.Event()

    async def _sender() -> None:
        while not stop_evt.is_set():
            try:
                await ws.send_json({"type": "state", "data": base_controller.status()})
            except Exception:
                stop_evt.set()
                return
            await asyncio.sleep(0.065)

    send_task = asyncio.create_task(_sender())
    try:
        while True:
            msg = await ws.receive_json()
            mtype = str(msg.get("type") or "")
            if mtype == "vel":
                try:
                    base_controller.set_velocity(
                        float(msg.get("vx", 0.0)),
                        float(msg.get("vy", 0.0)),
                        float(msg.get("omega", 0.0)),
                    )
                except RuntimeError:
                    pass
            elif mtype == "pulse":
                try:
                    base_controller.pulse(
                        float(msg.get("vx", 0.0)),
                        float(msg.get("vy", 0.0)),
                        float(msg.get("omega", 0.0)),
                        int(msg.get("duration_ms", 300)),
                    )
                except RuntimeError:
                    pass
            elif mtype == "stop":
                base_controller.stop()
            elif mtype == "estop":
                base_controller.trigger_estop()
    except (WebSocketDisconnect, Exception):
        pass
    finally:
        stop_evt.set()
        send_task.cancel()
        base_controller.stop()
