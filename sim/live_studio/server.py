"""Live MuJoCo 4.2.0 Closed-Loop + Procedural Lifelikeness Server for Cinnamoroll 5-DoF.

Runs REAL MuJoCo closed-loop physics (NO fake head servos!) at 500 Hz and streams
exact physical poses, internal linkage coordinates, and electromechanical telemetry
at 50 Hz over WebSocket to the Three.js Mute-First Playground UI.
"""

from __future__ import annotations

import asyncio
import json
import math
import random
import sys
import time
from pathlib import Path
from typing import Any

import mujoco
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

SIM_DIR = Path(__file__).resolve().parents[1]
if str(SIM_DIR) not in sys.path:
    sys.path.insert(0, str(SIM_DIR))

from build_mjcf import main as build_models
from phase2_neck_feasibility import NeckGeometry
from run_p2_verification import get_loop_residuals_mm, neck_ik_rad

app = FastAPI(title="Cinnamoroll 5-DoF MuJoCo Live Studio")

UI_HTML = Path(__file__).resolve().parent / "index.html"
MODEL_XML = SIM_DIR / "models" / "cinnamoroll_5dof.xml"
ASSETS_DIR = SIM_DIR.parent / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")


class ProceduralLifelikenessEngine:
    """Explainable layered procedural behavior engine (ADR-001 Mute-First).

    Layers:
      1) Slow breathing & micro ear twitch (continuous idle life)
      2) Attention state machine with habituation (don't stare like CCTV)
      3) Anticipation -> crisp main turn -> gentle settle on acoustic startle
      4) Touch-head pat interruption (soften, lean gently, happy ear flutter)
      5) Unified velocity/position safety limiter before 3D closed-loop IK
    """

    def __init__(self) -> None:
        self.state = "IDLE_BREATHE"
        self.state_t = 0.0
        self.t = 0.0
        self.target_xyz = np.array([0.60, 0.0, 0.42], dtype=float)
        self.has_target = False
        self.target_lock_t = 0.0
        self.glance_offset_yaw = 0.0
        self.glance_offset_pitch = 0.0
        self.next_glance_t = 3.5
        self.next_twitch_t = 2.0
        self.twitch_side = 1
        self.twitch_phase = 0.0

        # Smooth filtered pose goals (radians)
        self.cur_yaw = 0.0
        self.cur_pitch = math.radians(4.0)
        self.cur_roll = 0.0
        self.cur_ear_l = 0.0
        self.cur_ear_r = 0.0

        # P4 A/B mode: "true" (real closed-loop) vs "shifted" (time-shifted placebo)
        self.ab_mode = "true"
        self._history_ring: list[tuple[float, float, float, float, float]] = []

    def trigger_event(self, ev_type: str, payload: dict[str, Any]) -> None:
        if ev_type == "gaze_target":
            x = float(payload.get("x", 0.6))
            y = float(payload.get("y", 0.0))
            z = float(payload.get("z", 0.45))
            self.target_xyz = np.array([max(0.25, x), y, max(0.05, z)], dtype=float)
            self.has_target = True
            if self.state not in ("PAT_HEAD", "STARTLED"):
                self.state = "CURIOUS_LOOK"
                self.state_t = 0.0
                self.target_lock_t = 0.0
        elif ev_type == "clear_target":
            self.has_target = False
            self.state = "IDLE_BREATHE"
            self.state_t = 0.0
        elif ev_type == "clap_left":
            self.target_xyz = np.array([0.55, 0.48, 0.36], dtype=float)
            self.has_target = True
            self.state = "STARTLED"
            self.state_t = 0.0
        elif ev_type == "clap_right":
            self.target_xyz = np.array([0.55, -0.48, 0.36], dtype=float)
            self.has_target = True
            self.state = "STARTLED"
            self.state_t = 0.0
        elif ev_type == "pat_head":
            self.state = "PAT_HEAD"
            self.state_t = 0.0
        elif ev_type == "sleepy":
            self.has_target = False
            self.state = "SLEEPY_DOZE"
            self.state_t = 0.0
        elif ev_type == "wake":
            self.state = "IDLE_BREATHE"
            self.state_t = 0.0
        elif ev_type == "set_ab_mode":
            mode = str(payload.get("mode", "true"))
            if mode in ("true", "shifted"):
                self.ab_mode = mode

    def _compute_gaze_angles(self) -> tuple[float, float]:
        # Eye center ~ (0.048, 0, 0.155), built-in +15 deg neutral face upward bias
        dx = self.target_xyz[0] - 0.048
        dy = self.target_xyz[1]
        dz = self.target_xyz[2] - 0.155
        dist_xy = max(0.15, math.hypot(dx, dy))
        yaw = math.atan2(dy, dx)
        elev = math.atan2(dz, dist_xy)
        pitch = elev - math.radians(15.0)
        yaw = max(math.radians(-40.0), min(math.radians(40.0), yaw))
        pitch = max(math.radians(-14.0), min(math.radians(29.0), pitch))
        return yaw, pitch

    def step(self, dt: float) -> tuple[float, float, float, float, float]:
        self.t += dt
        self.state_t += dt

        # Continuous slow breathing + micro ear flutter
        breath_pitch = math.radians(1.6) * math.sin(2.0 * math.pi * 0.27 * self.t)
        breath_ear = math.radians(2.8) * math.sin(2.0 * math.pi * 0.27 * self.t - 0.5)

        # Occasional organic micro ear twitch
        twitch_l, twitch_r = 0.0, 0.0
        if self.t >= self.next_twitch_t:
            self.twitch_phase = 0.28
            self.twitch_side = random.choice([-1, 1])
            self.next_twitch_t = self.t + random.uniform(2.8, 6.2)
        if self.twitch_phase > 0.0:
            self.twitch_phase = max(0.0, self.twitch_phase - dt)
            pulse = math.sin(math.pi * (self.twitch_phase / 0.28))
            if self.twitch_side > 0:
                twitch_l = math.radians(11.0) * pulse
            else:
                twitch_r = math.radians(11.0) * pulse

        # Desired pose before smoothing
        yaw_d, pitch_d, roll_d = 0.0, math.radians(3.0), 0.0
        ear_l_d, ear_r_d = math.radians(6.0), math.radians(6.0)
        tau_smooth = 0.18

        if self.state == "STARTLED":
            g_yaw, g_pitch = self._compute_gaze_angles()
            if self.state_t < 0.12:
                # Anticipation freeze + sudden ear perk + tiny recoil
                yaw_d = self.cur_yaw
                pitch_d = min(math.radians(28.0), self.cur_pitch + math.radians(6.0))
                roll_d = math.radians(-5.0 if g_yaw > 0 else 5.0)
                ear_l_d = math.radians(42.0)
                ear_r_d = math.radians(42.0)
                tau_smooth = 0.05
            elif self.state_t < 0.85:
                # Crisp orient to sound with curious head tilt + asymmetric ear perk
                yaw_d = g_yaw
                pitch_d = g_pitch
                roll_d = math.radians(11.0 if g_yaw > 0 else -11.0)
                ear_l_d = math.radians(34.0 if g_yaw > 0 else 14.0)
                ear_r_d = math.radians(14.0 if g_yaw > 0 else 34.0)
                tau_smooth = 0.10
            else:
                self.state = "CURIOUS_LOOK"
                self.state_t = 0.0
                self.target_lock_t = 0.0

        elif self.state == "PAT_HEAD":
            # Stop tracking immediately, lean softly into hand, happy rhythmic ear flap
            yaw_d = self.cur_yaw * 0.85
            pitch_d = math.radians(-6.0) + math.radians(2.5) * math.sin(2.0 * math.pi * 1.1 * self.state_t)
            roll_d = math.radians(9.0) * math.sin(2.0 * math.pi * 0.55 * self.state_t)
            flap = math.radians(26.0) * (0.5 + 0.5 * math.sin(2.0 * math.pi * 1.6 * self.state_t))
            ear_l_d = math.radians(12.0) + flap
            ear_r_d = math.radians(12.0) + flap * 0.92
            tau_smooth = 0.14
            if self.state_t > 3.2:
                self.state = "CURIOUS_LOOK" if self.has_target else "IDLE_BREATHE"
                self.state_t = 0.0

        elif self.state == "SLEEPY_DOZE":
            yaw_d = math.radians(6.0) * math.sin(0.25 * self.t)
            nod = math.radians(-11.0) + math.radians(3.0) * math.sin(2.0 * math.pi * 0.18 * self.t)
            # Occasional drowsy head-bob catch
            if (self.state_t % 5.5) > 4.9:
                nod += math.radians(7.0)
            pitch_d = nod
            roll_d = math.radians(7.0)
            ear_l_d = math.radians(-16.0)
            ear_r_d = math.radians(-16.0)
            tau_smooth = 0.35

        elif self.state == "CURIOUS_LOOK" and self.has_target:
            self.target_lock_t += dt
            g_yaw, g_pitch = self._compute_gaze_angles()
            # Disney habituation: after 3.8s staring, briefly glance aside then return
            if self.target_lock_t > 3.8:
                phase = (self.target_lock_t - 3.8) % 5.5
                if phase < 1.6:
                    yaw_d = max(math.radians(-40.0), min(math.radians(40.0), g_yaw + math.radians(14.0)))
                    pitch_d = max(math.radians(-14.0), g_pitch - math.radians(5.0))
                    roll_d = math.radians(-8.0)
                    ear_l_d, ear_r_d = math.radians(10.0), math.radians(22.0)
                else:
                    yaw_d, pitch_d = g_yaw, g_pitch
                    roll_d = math.radians(8.0 * math.sin(0.7 * self.t))
                    ear_l_d, ear_r_d = math.radians(22.0), math.radians(16.0)
            else:
                yaw_d, pitch_d = g_yaw, g_pitch
                roll_d = math.radians(9.0 if g_yaw >= 0 else -9.0) * min(1.0, self.target_lock_t / 0.8)
                ear_l_d = math.radians(24.0 if g_yaw >= 0 else 12.0)
                ear_r_d = math.radians(12.0 if g_yaw >= 0 else 24.0)
            tau_smooth = 0.16

        else:
            # IDLE_BREATHE: organic wandering gaze & curious micro-postures
            if self.t >= self.next_glance_t:
                self.glance_offset_yaw = math.radians(random.uniform(-24.0, 24.0))
                self.glance_offset_pitch = math.radians(random.uniform(-6.0, 14.0))
                self.next_glance_t = self.t + random.uniform(2.6, 5.2)
            yaw_d = self.glance_offset_yaw
            pitch_d = self.glance_offset_pitch + breath_pitch
            roll_d = math.radians(6.0) * math.sin(0.45 * self.t)
            ear_l_d = math.radians(8.0) + breath_ear + twitch_l
            ear_r_d = math.radians(8.0) + breath_ear + twitch_r
            tau_smooth = 0.28

        if self.state != "IDLE_BREATHE":
            pitch_d += breath_pitch * 0.6
            ear_l_d += breath_ear + twitch_l * 0.5
            ear_r_d += breath_ear + twitch_r * 0.5

        # Clamp strictly to ADR-001 verified safe box
        yaw_d = max(math.radians(-40.0), min(math.radians(40.0), yaw_d))
        pitch_d = max(math.radians(-14.5), min(math.radians(29.5), pitch_d))
        roll_d = max(math.radians(-14.5), min(math.radians(14.5), roll_d))
        ear_l_d = max(math.radians(-20.0), min(math.radians(52.0), ear_l_d))
        ear_r_d = max(math.radians(-20.0), min(math.radians(52.0), ear_r_d))

        alpha = min(1.0, dt / max(0.02, tau_smooth))
        self.cur_yaw += alpha * (yaw_d - self.cur_yaw)
        self.cur_pitch += alpha * (pitch_d - self.cur_pitch)
        self.cur_roll += alpha * (roll_d - self.cur_roll)

        # Gate-02 Q1 hard slew-rate limiter on ears (<= 2.8 rad/s) to keep SCS0009
        # repeated peak torque strictly <= 0.049 N·m (forbid 2.2 Hz step inputs!)
        max_ear_step = 2.8 * dt
        dl = max(-max_ear_step, min(max_ear_step, alpha * (ear_l_d - self.cur_ear_l)))
        dr = max(-max_ear_step, min(max_ear_step, alpha * (ear_r_d - self.cur_ear_r)))
        self.cur_ear_l += dl
        self.cur_ear_r += dr

        pose = (self.cur_yaw, self.cur_pitch, self.cur_roll, self.cur_ear_l, self.cur_ear_r)
        self._history_ring.append(pose)
        if len(self._history_ring) > 350:  # ~7s buffer at 50 Hz
            self._history_ring.pop(0)

        if self.ab_mode == "shifted" and len(self._history_ring) > 200:
            return self._history_ring[0]  # 4-second delayed placebo for P4 blind test!
        return pose


class SimSession:
    def __init__(self) -> None:
        if not MODEL_XML.exists():
            build_models()
        self.model = mujoco.MjModel.from_xml_path(str(MODEL_XML))
        self.data = mujoco.MjData(self.model)
        self.geom = NeckGeometry()
        self.brain = ProceduralLifelikenessEngine()
        self.servo_temp_c = 26.5
        # Gate-02 Q2 realistic offset-gear backlash (m0.8 24T/36T, 0.10mm -> ~0.40 deg deadband)
        self._yaw_backlash_half_rad = math.radians(0.20)
        self._yaw_effective_cmd = 0.0

        self.id_yaw = self.model.joint("neck_yaw").qposadr[0]
        self.id_hp = self.model.joint("head_pitch").qposadr[0]
        self.id_hr = self.model.joint("head_roll").qposadr[0]
        self.id_el = self.model.joint("ear_left_joint").qposadr[0]
        self.id_er = self.model.joint("ear_right_joint").qposadr[0]
        self.id_sl = self.model.joint("servo_left_joint").qposadr[0]
        self.id_sr = self.model.joint("servo_right_joint").qposadr[0]

    def step_frame(self, frame_dt: float = 0.02) -> dict[str, Any]:
        yaw_cmd, pitch_cmd, roll_cmd, ear_l_cmd, ear_r_cmd = self.brain.step(frame_dt)
        # Apply m0.8 24T/36T offset-gear backlash deadband (±0.20 deg) on Yaw command
        if yaw_cmd > self._yaw_effective_cmd + self._yaw_backlash_half_rad:
            self._yaw_effective_cmd = yaw_cmd - self._yaw_backlash_half_rad
        elif yaw_cmd < self._yaw_effective_cmd - self._yaw_backlash_half_rad:
            self._yaw_effective_cmd = yaw_cmd + self._yaw_backlash_half_rad
        th_l, th_r = neck_ik_rad(pitch_cmd, roll_cmd, self.geom)

        n_sub = max(1, int(round(frame_dt / self.model.opt.timestep)))
        max_res_mm = 0.0
        peak_tau = 0.0
        for _ in range(n_sub):
            self.data.ctrl[0] = self._yaw_effective_cmd
            self.data.ctrl[1] = th_l
            self.data.ctrl[2] = th_r
            self.data.ctrl[3] = ear_l_cmd
            self.data.ctrl[4] = ear_r_cmd
            mujoco.mj_step(self.model, self.data)
            rl, rr = get_loop_residuals_mm(self.model, self.data)
            max_res_mm = max(max_res_mm, rl, rr)
            peak_tau = max(
                peak_tau,
                abs(float(self.data.actuator_force[1])),
                abs(float(self.data.actuator_force[2])),
            )

        # Online lumped thermal update (plush_nominal R_th=32 K/W, C_th=18 J/K)
        i_m = peak_tau / 0.293
        p_loss = (i_m ** 2) * 4.0 + 0.36
        dT = (p_loss - (self.servo_temp_c - 25.0) / 32.0) / 18.0
        self.servo_temp_c += dT * frame_dt

        # Extract real physical 3D coordinates of internal linkage for X-Ray view
        def site_pos(name: str) -> list[float]:
            p = self.data.site(name).xpos
            return [round(float(p[0]), 4), round(float(p[1]), 4), round(float(p[2]), 4)]

        def body_pos(name: str) -> list[float]:
            p = self.data.body(name).xpos
            return [round(float(p[0]), 4), round(float(p[1]), 4), round(float(p[2]), 4)]

        return {
            "t": round(float(self.data.time), 3),
            "state": self.brain.state,
            "ab_mode": self.brain.ab_mode,
            "has_target": self.brain.has_target,
            "target_xyz": [round(float(v), 3) for v in self.brain.target_xyz],
            # Actual MuJoCo closed-loop physics angles (radians)
            "q": {
                "yaw": round(float(self.data.qpos[self.id_yaw]), 4),
                "pitch": round(float(self.data.qpos[self.id_hp]), 4),
                "roll": round(float(self.data.qpos[self.id_hr]), 4),
                "ear_l": round(float(self.data.qpos[self.id_el]), 4),
                "ear_r": round(float(self.data.qpos[self.id_er]), 4),
                "servo_l": round(float(self.data.qpos[self.id_sl]), 4),
                "servo_r": round(float(self.data.qpos[self.id_sr]), 4),
            },
            # Real 3D linkage points in world frame (m) for X-Ray visualization
            "linkage": {
                "horn_l_base": body_pos("horn_left"),
                "horn_l_tip": body_pos("rod_left"),
                "rod_l_top": site_pos("rod_left_top"),
                "head_l_att": site_pos("head_attach_left"),
                "horn_r_base": body_pos("horn_right"),
                "horn_r_tip": body_pos("rod_right"),
                "rod_r_top": site_pos("rod_right_top"),
                "head_r_att": site_pos("head_attach_right"),
                "ujoint": body_pos("u_joint_pitch"),
            },
            "telemetry": {
                "residual_mm": round(max_res_mm, 4),
                "peak_torque_mNm": round(peak_tau * 1e3, 1),
                "ear_tau_mNm": round(
                    max(abs(float(self.data.actuator_force[3])), abs(float(self.data.actuator_force[4]))) * 1e3, 1
                ),
                "servo_temp_c": round(self.servo_temp_c, 2),
                "ear_l_tip_z_mm": round(float(self.data.site("ear_left_tip").xpos[2]) * 1e3, 1),
                "ear_r_tip_z_mm": round(float(self.data.site("ear_right_tip").xpos[2]) * 1e3, 1),
            },
        }


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return UI_HTML.read_text(encoding="utf-8")


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {"status": "ok", "mujoco": mujoco.__version__, "model": MODEL_XML.name}


@app.websocket("/ws")
async def ws_sim(websocket: WebSocket) -> None:
    await websocket.accept()
    session = SimSession()

    async def recv_loop() -> None:
        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            session.brain.trigger_event(msg.get("type", ""), msg)

    recv_task = asyncio.create_task(recv_loop())
    try:
        while True:
            t0 = time.perf_counter()
            frame = session.step_frame(0.02)
            await websocket.send_text(json.dumps(frame))
            elapsed = time.perf_counter() - t0
            await asyncio.sleep(max(0.002, 0.02 - elapsed))
    except WebSocketDisconnect:
        pass
    finally:
        recv_task.cancel()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8788, log_level="info")
