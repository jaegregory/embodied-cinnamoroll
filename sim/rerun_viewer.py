"""Rerun.io Mechatronics & Lifelikeness Visualizer for Cinnamoroll 5-DoF (MuJoCo 4.2.0).

Records or live-streams a 16-second rich closed-loop scenario (idle breathing -> left clap
startle -> right gaze switch -> head-pat interruption -> sleepy doze) with:
  - 3D closed-loop 2-RUS linkage, central U-joint, weighted base, 3-mic array, ears & head
  - Right-eye camera 78° FOV pinhole frustum + gaze target orb
  - Synchronized electromechanical waveforms (angles, torques vs 49 mN·m SCS0009 limit,
    closed-loop residual vs 0.5 mm limit, servo temp vs 60°C, bus voltage vs 5.5 V)
  - Behavior state transition log

Usage (in WSL Ubuntu-24.04):
  python rerun_viewer.py --save outputs/cinnamoroll_telemetry.rrd
  python rerun_viewer.py --web   # opens interactive browser viewer at http://127.0.0.1:9090
"""

from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

import numpy as np
import rerun as rr

SIM_DIR = Path(__file__).resolve().parent
LIVE_DIR = SIM_DIR / "live_studio"
for p in (str(SIM_DIR), str(LIVE_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import server  # noqa: E402


def log_scalar(path: str, value: float) -> None:
    if hasattr(rr, "Scalars"):
        rr.log(path, rr.Scalars(float(value)))
    else:
        rr.log(path, rr.Scalar(float(value)))


def set_time_s(t: float) -> None:
    if hasattr(rr, "set_time"):
        rr.set_time("sim_time", duration=t)
    else:
        rr.set_time_seconds("sim_time", t)


def record_scenario(duration_s: float = 16.0, dt: float = 0.02) -> None:
    rr.log("world", rr.ViewCoordinates.RIGHT_HAND_Z_UP, static=True)

    # Static reference desk pad & base outline
    angles = np.linspace(0, 2 * math.pi, 49)
    desk_ring = np.column_stack([0.16 * np.cos(angles), 0.16 * np.sin(angles), np.zeros_like(angles)])
    base_ring = np.column_stack([0.052 * np.cos(angles), 0.058 * np.sin(angles), np.full_like(angles, 0.005)])
    rr.log(
        "world/desk_and_base",
        rr.LineStrips3D([desk_ring, base_ring], colors=[[160, 174, 192], [51, 65, 85]], radii=[0.001, 0.002]),
        static=True,
    )

    # Static fixed 3-mic array points on torso
    mics = np.array([[0.0, 0.042, 0.072], [0.0, -0.042, 0.072], [0.048, 0.0, 0.058]])
    rr.log("world/sensors/mics_3x", rr.Points3D(mics, radii=0.005, colors=[34, 197, 94], labels=["Mic L", "Mic R", "Mic F"]), static=True)

    # Static lower bay battery + PCB placeholder box (z=12..46 mm)
    rr.log(
        "world/electronics/battery_pcb_bay",
        rr.Boxes3D(centers=[[0.0, 0.0, 0.029]], half_sizes=[[0.032, 0.036, 0.017]], colors=[[245, 158, 11, 140]], labels=["2S LiPo + ESP32-S3 + 6V/8A Buck"]),
        static=True,
    )

    # Deterministic stimulus script for showcase
    script = [
        (1.5, "clap_left", {}, "Stimulus: Clap Left (Startle)"),
        (4.8, "gaze_target", {"x": 0.45, "y": -0.28, "z": 0.46}, "Stimulus: Person Right Near (0.45m)"),
        (8.8, "pat_head", {}, "Stimulus: Pat Head (Interrupt Tracking)"),
        (12.2, "sleepy", {}, "Stimulus: Idle -> Sleepy Doze"),
    ]
    next_ev = 0

    sim = server.SimSession()
    last_state = ""
    n_frames = int(round(duration_s / dt))

    for k in range(n_frames):
        t = k * dt
        while next_ev < len(script) and t >= script[next_ev][0]:
            _, ev_t, payload, note = script[next_ev]
            sim.brain.trigger_event(ev_t, payload)
            set_time_s(t)
            rr.log("behavior/events", rr.TextLog(note))
            next_ev += 1

        frame = sim.step_frame(dt)
        set_time_s(t)

        if frame["state"] != last_state:
            rr.log("behavior/state", rr.TextLog(f"State -> {frame['state']}"))
            last_state = frame["state"]

        # 3D real linkage & bones directly from MuJoCo
        L = frame["linkage"]
        u = np.array(L["ujoint"])
        strips = [
            np.array([[0.0, 0.0, 0.055], u]),                           # central hollow post
            np.array([L["horn_l_base"], L["horn_l_tip"]]),              # left servo horn
            np.array([L["horn_r_base"], L["horn_r_tip"]]),              # right servo horn
            np.array([L["horn_l_tip"], L["rod_l_top"]]),                # left pushrod
            np.array([L["horn_r_tip"], L["rod_r_top"]]),                # right pushrod
        ]
        colors = [[100, 116, 139], [37, 99, 235], [37, 99, 235], [220, 38, 38], [220, 38, 38]]
        rr.log("world/mech/linkage_2rus", rr.LineStrips3D(strips, colors=colors, radii=0.0028))

        # Head & ears 3D positions from MuJoCo
        head_p = sim.data.body("head").xpos.copy()
        head_p[2] += 0.040
        ear_l_root = sim.data.body("ear_left").xpos.copy()
        ear_l_tip = sim.data.site("ear_left_tip").xpos.copy()
        ear_r_root = sim.data.body("ear_right").xpos.copy()
        ear_r_tip = sim.data.site("ear_right_tip").xpos.copy()
        rr.log(
            "world/body/head_and_ears",
            rr.Ellipsoids3D(
                centers=[head_p, [0.0, 0.0, 0.052]],
                half_sizes=[[0.043, 0.059, 0.041], [0.052, 0.058, 0.048]],
                colors=[[240, 244, 248, 120], [226, 232, 240, 110]],
            ),
        )
        rr.log(
            "world/body/ear_bones",
            rr.LineStrips3D([[ear_l_root, ear_l_tip], [ear_r_root, ear_r_tip]], colors=[[236, 72, 153], [236, 72, 153]], radii=0.006),
        )

        # Face gaze vector ray from right eye (+15 deg bias)
        fg_pos = sim.data.site("face_gaze").xpos.copy()
        fg_mat = sim.data.site("face_gaze").xmat.reshape(3, 3)
        eye_pos = fg_pos + fg_mat @ np.array([0.0, -0.024, 0.0])
        gaze_end = eye_pos + fg_mat[:, 0] * 0.45
        rr.log("world/sensors/gaze_ray", rr.LineStrips3D([[eye_pos, gaze_end]], colors=[[14, 165, 233]], radii=0.002))

        if frame["has_target"]:
            rr.log("world/target_orb", rr.Points3D([frame["target_xyz"]], radii=0.016, colors=[56, 189, 248], labels=["Target"]))

        # Synchronized electromechanical waveforms
        q = frame["q"]
        tm = frame["telemetry"]
        deg = 180.0 / math.pi
        log_scalar("telemetry/angles/yaw_deg", q["yaw"] * deg)
        log_scalar("telemetry/angles/pitch_deg", q["pitch"] * deg)
        log_scalar("telemetry/angles/roll_deg", q["roll"] * deg)
        log_scalar("telemetry/angles/ear_left_deg", q["ear_l"] * deg)
        log_scalar("telemetry/angles/ear_right_deg", q["ear_r"] * deg)

        log_scalar("telemetry/torque/neck_peak_mNm", tm["peak_torque_mNm"])
        log_scalar("telemetry/torque/ear_peak_mNm", tm["ear_tau_mNm"])
        log_scalar("telemetry/torque/scs0009_safe_49mNm", 49.0)

        log_scalar("telemetry/closed_loop/residual_mm", tm["residual_mm"])
        log_scalar("telemetry/closed_loop/limit_0_5mm", 0.5)

        log_scalar("telemetry/thermal/servo_temp_C", tm["servo_temp_c"])
        log_scalar("telemetry/thermal/limit_60C", 60.0)

        # Instantaneous estimated bus voltage (R_path = 0.12 Ohm)
        i_est = 0.30 + (tm["peak_torque_mNm"] * 1e-3 / 0.293) * 2.0
        v_bus = 6.0 - i_est * 0.12
        log_scalar("telemetry/power/bus_voltage_V", v_bus)
        log_scalar("telemetry/power/limit_5_5V", 5.5)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", default=str(SIM_DIR / "outputs" / "cinnamoroll_telemetry.rrd"))
    ap.add_argument("--web", action="store_true", help="Serve Rerun web viewer on http://127.0.0.1:9090")
    ap.add_argument("--duration", type=float, default=16.0)
    args = ap.parse_args()

    rr.init("cinnamoroll_5dof_mechatronics")
    if args.web:
        if hasattr(rr, "serve_web_viewer"):
            server_uri = rr.serve_grpc(grpc_port=9876)
            rr.serve_web_viewer(open_browser=False, web_port=9090, connect_to=server_uri)
        else:
            rr.serve_web(open_browser=False, web_port=9090)
        record_scenario(duration_s=args.duration)
        print("RERUN_WEB_READY: http://127.0.0.1:9090", flush=True)
        while True:
            time.sleep(1.0)
    else:
        rr.save(args.save)
        record_scenario(duration_s=args.duration)
        print("RERUN_SAVED_OK:", args.save)


if __name__ == "__main__":
    main()
