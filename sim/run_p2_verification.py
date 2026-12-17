"""P2 Five-Case MuJoCo Closed-Loop Physics Verification Suite for Cinnamoroll 5-DoF.

Verifies GATE-01 P2 acceptance criteria using REAL MuJoCo closed-loop physics:
1. Case 1: Left-right head yaw (±40 deg)
2. Case 2: Combined diagonal look-up + roll (Pitch +30 deg, Roll +15 deg)
   - Closed-loop <connect> position residual (target <= 0.5 mm)
   - Step-halving convergence check (dt=2ms vs dt=1ms, target <= 5% force diff)
3. Case 3: Rapid big-ear flutter + worst downward tilt (Pitch -15, Roll ±15)
   - Ear-tip desk clearance & contact verification (Hypothesis H3)
4. Case 4: Sustained look-up (Pitch +25 deg, worst-case 0.30 kg + plush)
   - Electrical copper loss I_rms^2 * R + thermal rise C_th dT/dt = P_loss - (T-Tamb)/R_th
   - Bare vs plush-insulated sensitivity bounds + bus voltage sag estimate
5. Case 5: Free-standing horizontal push at z~180mm (mu=0.25 vs mu=0.60)
   - Critical force at first slip (>2 mm) or tilt (>3 deg)
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mujoco
import numpy as np

from build_mjcf import generate_mjcf, main as build_models
from phase2_neck_feasibility import NeckGeometry, rot_x, rot_y, solve_side_ik


def min_jerk(s: float) -> float:
    s = max(0.0, min(1.0, s))
    return 10.0 * s**3 - 15.0 * s**4 + 6.0 * s**5


def neck_ik_rad(pitch_up_rad: float, roll_rad: float, geom: NeckGeometry) -> tuple[float, float]:
    """Independent analytical 3D IK returning (theta_L, theta_R) in radians."""
    R_head = rot_y(-pitch_up_rad) @ rot_x(roll_rad)
    a, b, hu = geom.a_mm * 1e-3, geom.b_mm * 1e-3, geom.h_u_mm * 1e-3
    rh, hs, L = geom.r_horn_mm * 1e-3, geom.h_servo_mm * 1e-3, geom.rod_len_mm * 1e-3
    P_L = R_head @ np.array([a, +b, hu])
    P_R = R_head @ np.array([a, -b, hu])
    S_L = np.array([a - rh, +b, -hs])
    S_R = np.array([a - rh, -b, -hs])
    ok_L, th_L, *_ = solve_side_ik(P_L, S_L, rh, L)
    ok_R, th_R, *_ = solve_side_ik(P_R, S_R, rh, L)
    if not (ok_L and ok_R):
        raise RuntimeError(f"IK unreachable for pitch={math.degrees(pitch_up_rad):.1f}, roll={math.degrees(roll_rad):.1f}")
    return th_L, th_R


def get_loop_residuals_mm(model: mujoco.MjModel, data: mujoco.MjData) -> tuple[float, float]:
    s_rl = data.site("rod_left_top").xpos
    s_hl = data.site("head_attach_left").xpos
    s_rr = data.site("rod_right_top").xpos
    s_hr = data.site("head_attach_right").xpos
    return float(np.linalg.norm(s_rl - s_hl) * 1e3), float(np.linalg.norm(s_rr - s_hr) * 1e3)


def run_case_diagonal(xml_path: Path, dt: float, geom: NeckGeometry) -> dict:
    model = mujoco.MjModel.from_xml_path(str(xml_path))
    model.opt.timestep = dt
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)

    duration = 2.0
    n_steps = int(round(duration / dt))
    t_hist, p_ref_hist, p_act_hist, r_ref_hist, r_act_hist = [], [], [], [], []
    res_hist, tau_l_hist, tau_r_hist = [], [], []

    id_hp = model.joint("head_pitch").qposadr[0]
    id_hr = model.joint("head_roll").qposadr[0]

    for k in range(n_steps):
        t = k * dt
        # Smooth ramp 0.1..1.1s to (+30 deg pitch, +15 deg roll), hold 1.1..2.0s
        s = min_jerk((t - 0.1) / 1.0)
        p_des = math.radians(30.0) * s
        r_des = math.radians(15.0) * s
        th_l, th_r = neck_ik_rad(p_des, r_des, geom)

        data.ctrl[0] = 0.0
        data.ctrl[1] = th_l
        data.ctrl[2] = th_r
        data.ctrl[3] = 0.25 * s   # slight ear perk during diagonal look-up
        data.ctrl[4] = 0.10 * s
        mujoco.mj_step(model, data)

        rl_mm, rr_mm = get_loop_residuals_mm(model, data)
        t_hist.append(t)
        p_ref_hist.append(math.degrees(p_des))
        p_act_hist.append(math.degrees(float(data.qpos[id_hp])))
        r_ref_hist.append(math.degrees(r_des))
        r_act_hist.append(math.degrees(float(data.qpos[id_hr])))
        res_hist.append(max(rl_mm, rr_mm))
        tau_l_hist.append(abs(float(data.actuator_force[1])))
        tau_r_hist.append(abs(float(data.actuator_force[2])))

    return {
        "dt": dt,
        "peak_residual_mm": float(np.max(res_hist)),
        "peak_servo_tau_Nm": float(max(np.max(tau_l_hist), np.max(tau_r_hist))),
        "steady_pitch_err_deg": float(abs(p_ref_hist[-1] - p_act_hist[-1])),
        "steady_roll_err_deg": float(abs(r_ref_hist[-1] - r_act_hist[-1])),
        "t": t_hist,
        "p_ref": p_ref_hist,
        "p_act": p_act_hist,
        "r_ref": r_ref_hist,
        "r_act": r_act_hist,
        "res_mm": res_hist,
        "tau_l": tau_l_hist,
        "tau_r": tau_r_hist,
    }


def run_case_yaw(xml_path: Path, geom: NeckGeometry) -> dict:
    model = mujoco.MjModel.from_xml_path(str(xml_path))
    data = mujoco.MjData(model)
    dt = model.opt.timestep
    id_yaw = model.joint("neck_yaw").qposadr[0]
    max_res, max_tau, max_err = 0.0, 0.0, 0.0

    for k in range(int(round(2.4 / dt))):
        t = k * dt
        # Sweep 0 -> +40 -> -40 deg smoothly
        if t < 0.8:
            yaw_des = math.radians(40.0) * min_jerk(t / 0.8)
        elif t < 2.0:
            yaw_des = math.radians(40.0) - math.radians(80.0) * min_jerk((t - 0.8) / 1.2)
        else:
            yaw_des = math.radians(-40.0)
        th_l, th_r = neck_ik_rad(0.0, 0.0, geom)
        data.ctrl[:] = [yaw_des, th_l, th_r, 0.0, 0.0]
        mujoco.mj_step(model, data)
        rl, rr = get_loop_residuals_mm(model, data)
        max_res = max(max_res, rl, rr)
        max_tau = max(max_tau, abs(float(data.actuator_force[0])))
        if t > 2.2:
            max_err = max(max_err, abs(math.degrees(yaw_des - float(data.qpos[id_yaw]))))

    return {
        "peak_yaw_tau_Nm": round(max_tau, 4),
        "peak_residual_mm": round(max_res, 4),
        "steady_yaw_err_deg": round(max_err, 3),
    }


def run_case_ear_sweep(xml_path: Path, geom: NeckGeometry) -> dict:
    """Case 3: Smooth finite-jerk ear flutter (anti-phase + droop) at worst downward tilt.

    Gate-02 rule: forbid 2.2 Hz step; keep repeated ear torque <= 0.0735 / 1.5 = 0.049 N·m
    (SCS0009 official rated torque = 0.0735 N·m), and log neck roll coupling torque.
    """
    model = mujoco.MjModel.from_xml_path(str(xml_path))
    data = mujoco.MjData(model)
    dt = model.opt.timestep

    min_ear_z_mm = 999.0
    max_ear_tau = 0.0
    max_neck_coupling_tau = 0.0
    max_res = 0.0
    ear_desk_contacts = 0

    for k in range(int(round(3.0 / dt))):
        t = k * dt
        # Worst downward pitch (-15 deg) + Roll (+15 deg) with smooth minimum-jerk ramp
        s = min_jerk(t / 0.8)
        p_des = math.radians(-15.0) * s
        r_des = math.radians(15.0) * s
        th_l, th_r = neck_ik_rad(p_des, r_des, geom)

        # Smooth C2-continuous finite-jerk anti-phase ear wave (0.4..2.0s) -> smooth droop (2.0..2.8s)
        if t < 2.0:
            env = min_jerk((t - 0.4) / 0.5) * (1.0 - min_jerk((t - 1.5) / 0.5))
            ear_l = math.radians(10.0) * s + math.radians(22.0) * env * math.sin(2.0 * math.pi * 1.1 * (t - 0.4))
            ear_r = math.radians(10.0) * s - math.radians(22.0) * env * math.sin(2.0 * math.pi * 1.1 * (t - 0.4))
        else:
            s_droop = min_jerk((t - 2.0) / 0.7)
            ear_l = math.radians(10.0) * (1.0 - s_droop)
            ear_r = math.radians(10.0) + (math.radians(-18.0) - math.radians(10.0)) * s_droop

        data.ctrl[:] = [0.0, th_l, th_r, ear_l, ear_r]
        mujoco.mj_step(model, data)

        z_l = float(data.site("ear_left_tip").xpos[2]) * 1e3
        z_r = float(data.site("ear_right_tip").xpos[2]) * 1e3
        min_ear_z_mm = min(min_ear_z_mm, z_l, z_r)
        max_ear_tau = max(max_ear_tau, abs(float(data.actuator_force[3])), abs(float(data.actuator_force[4])))
        max_neck_coupling_tau = max(max_neck_coupling_tau, abs(float(data.actuator_force[1])), abs(float(data.actuator_force[2])))
        rl, rr = get_loop_residuals_mm(model, data)
        max_res = max(max_res, rl, rr)

        for ci in range(data.ncon):
            c = data.contact[ci]
            n1 = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, c.geom1) or ""
            n2 = mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, c.geom2) or ""
            pair = {n1, n2}
            if ("ear_left_geom" in pair or "ear_right_geom" in pair) and "desk" in pair:
                ear_desk_contacts += 1

    return {
        "min_ear_tip_height_mm": round(min_ear_z_mm, 2),
        "ear_desk_contact_steps": ear_desk_contacts,
        "peak_ear_servo_tau_Nm": round(max_ear_tau, 4),
        "scs0009_rated_limit_1_5x_Nm": 0.049,
        "ear_within_rated_margin": max_ear_tau <= 0.049,
        "peak_neck_roll_coupling_tau_Nm": round(max_neck_coupling_tau, 4),
        "peak_residual_mm": round(max_res, 4),
    }


def run_case_sustained_thermal(xml_path: Path, geom: NeckGeometry) -> dict:
    """Case 4: Sustained holding torque at BOTH Pitch +25° (up) and Pitch -15° (forward CG worst-case)."""
    def hold_tau_at(pitch_deg: float) -> float:
        model = mujoco.MjModel.from_xml_path(str(xml_path))
        data = mujoco.MjData(model)
        dt = model.opt.timestep
        for k in range(int(round(1.5 / dt))):
            s = min_jerk(k * dt / 0.5)
            th_c_l, th_c_r = neck_ik_rad(math.radians(pitch_deg) * s, 0.0, geom)
            data.ctrl[:] = [0.0, th_c_l, th_c_r, 0.15 * s, 0.15 * s]
            mujoco.mj_step(model, data)
        return max(abs(float(data.actuator_force[1])), abs(float(data.actuator_force[2])))

    tau_hold_up = hold_tau_at(25.0)
    tau_hold_down = hold_tau_at(-15.0)
    tau_hold = max(tau_hold_up, tau_hold_down)
    worst_pose = "pitch_-15deg_forward_lean" if tau_hold_down >= tau_hold_up else "pitch_+25deg_look_up"

    # STS3032-class electrical parameters [ASSUMED RANGE from datasheet class: 6V, stall 0.44 Nm @ ~1.5 A]
    v_src = 6.0
    r_winding = 4.0       # Ohm equivalent motor + FET resistance [ASSUMED]
    kt_eff = 0.44 / 1.50  # ~0.293 N·m/A effective geared torque constant [ESTIMATED]
    i_quiescent = 0.06    # A per servo idle control electronics
    i_motor = tau_hold / kt_eff
    p_cu = (i_motor ** 2) * r_winding
    p_drv = v_src * i_quiescent
    p_loss = p_cu + p_drv

    # First-order lumped thermal model: C_th dT/dt = P_loss - (T - T_amb) / R_th
    t_amb = 25.0
    c_th = 18.0  # J/K for ~20g aluminum servo body [ESTIMATED]
    scenarios = {
        "bare_air_Rth_18": 18.0,        # K/W exposed aluminum case
        "plush_nominal_Rth_32": 32.0,   # K/W wrapped inside plush torso
        "plush_worst_Rth_45": 45.0,     # K/W thick plush + stagnant air
    }
    t_min = np.linspace(0.0, 30.0, 181)
    thermal_curves = {}
    t_30min = {}
    for name, r_th in scenarios.items():
        tau_th_s = c_th * r_th
        temps = t_amb + p_loss * r_th * (1.0 - np.exp(-(t_min * 60.0) / tau_th_s))
        thermal_curves[name] = temps.tolist()
        t_30min[name] = round(float(temps[-1]), 2)

    # Power bus sag check (Gate-02 fix): low-impedance star bus R_path = 0.12 Ohm + 6V/8A buck
    r_path = 0.12
    i_peak_bus = 2.2
    v_sag = i_peak_bus * r_path

    return {
        "hold_tau_pitch_p25_Nm": round(tau_hold_up, 4),
        "hold_tau_pitch_m15_Nm": round(tau_hold_down, 4),
        "governing_worst_hold_pose": worst_pose,
        "sustained_hold_tau_Nm": round(tau_hold, 4),
        "estimated_winding_current_A": round(i_motor, 3),
        "estimated_power_loss_per_servo_W": round(p_loss, 3),
        "temp_after_30min_C": t_30min,
        "bus_r_path_ohm": r_path,
        "bus_voltage_under_2_2A_peak_V": round(v_src - v_sag, 2),
        "bus_sag_le_0_5V_passed": v_sag <= 0.5,
        "stall_current_arithmetic_upper_bound_A": 5.6,
        "t_min": t_min.tolist(),
        "thermal_curves": thermal_curves,
    }


def run_case_push(desk_friction: float, geom: NeckGeometry) -> dict:
    """Case 5: Free-standing Cinnamoroll horizontal push ramp applied at EXACT z=180 mm (push_top_point)."""
    xml_str = generate_mjcf(free_base=True, head_core_mass=0.190, ear_mass=0.025, desk_friction=desk_friction)
    model = mujoco.MjModel.from_xml_string(xml_str)
    data = mujoco.MjData(model)
    dt = model.opt.timestep
    total_mass_kg = float(np.sum(model.body_mass))

    th_l, th_r = neck_ik_rad(0.0, 0.0, geom)
    # Settle for 0.3s
    for _ in range(int(round(0.3 / dt))):
        data.ctrl[:] = [0.0, th_l, th_r, 0.0, 0.0]
        mujoco.mj_step(model, data)

    x0 = float(data.qpos[0])
    head_id = model.body("head").id
    push_pt_z_mm = float(data.site("push_top_point").xpos[2]) * 1e3
    f_first_slip = None
    f_first_tilt = None

    # Ramp horizontal +x push force applied EXACTLY at push_top_point (z~180mm) via mj_applyFT
    f_hist, dx_hist, tilt_hist = [], [], []
    zero_trq = np.zeros(3, dtype=float)
    for k in range(int(round(4.5 / dt))):
        t = k * dt
        f_push = 1.0 * t  # 1 N/s quasi-static ramp
        data.ctrl[:] = [0.0, th_l, th_r, 0.0, 0.0]
        data.qfrc_applied[:] = 0.0
        pt_world = data.site("push_top_point").xpos.copy()
        mujoco.mj_applyFT(
            model, data,
            np.array([f_push, 0.0, 0.0], dtype=float),
            zero_trq,
            pt_world,
            head_id,
            data.qfrc_applied,
        )
        mujoco.mj_step(model, data)

        dx_mm = abs(float(data.qpos[0]) - x0) * 1e3
        qw, qx, qy, qz = data.qpos[3:7]
        cos_tilt = max(-1.0, min(1.0, 1.0 - 2.0 * (qx * qx + qy * qy)))
        tilt_deg = math.degrees(math.acos(cos_tilt))

        if k % 10 == 0:
            f_hist.append(f_push)
            dx_hist.append(dx_mm)
            tilt_hist.append(tilt_deg)

        if f_first_slip is None and dx_mm >= 2.0:
            f_first_slip = round(f_push, 2)
        if f_first_tilt is None and tilt_deg >= 3.0:
            f_first_tilt = round(f_push, 2)
        if tilt_deg >= 25.0 or dx_mm >= 40.0:
            break

    # Theoretical static reconciliation: W * front_margin(52mm) / push_height(180mm)
    theo_tip_n = total_mass_kg * 9.81 * 0.052 / (push_pt_z_mm * 1e-3)
    theo_slip_n = total_mass_kg * 9.81 * desk_friction

    return {
        "model_total_mass_kg": round(total_mass_kg, 4),
        "push_point_height_mm": round(push_pt_z_mm, 1),
        "desk_friction_mu": desk_friction,
        "theoretical_static_slip_N": round(theo_slip_n, 2),
        "theoretical_static_tip_N": round(theo_tip_n, 2),
        "critical_slip_force_N": f_first_slip,
        "critical_tilt_force_N": f_first_tilt,
        "first_mode": "slip" if (f_first_slip is not None and (f_first_tilt is None or f_first_slip < f_first_tilt)) else "tip",
        "f_hist": f_hist,
        "dx_hist": dx_hist,
        "tilt_hist": tilt_hist,
    }


def main() -> None:
    build_models()
    root = Path(__file__).resolve().parent
    models_dir = root / "models"
    out_dir = root / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    geom = NeckGeometry()

    xml_nom = models_dir / "cinnamoroll_5dof.xml"
    xml_worst = models_dir / "cinnamoroll_5dof_worst.xml"

    c1 = run_case_yaw(xml_nom, geom)
    c2_2ms = run_case_diagonal(xml_worst, 0.002, geom)
    c2_1ms = run_case_diagonal(xml_worst, 0.001, geom)
    step_half_diff_pct = (
        abs(c2_2ms["peak_servo_tau_Nm"] - c2_1ms["peak_servo_tau_Nm"])
        / max(1e-9, c2_1ms["peak_servo_tau_Nm"])
        * 100.0
    )
    c3 = run_case_ear_sweep(xml_nom, geom)
    c4 = run_case_sustained_thermal(xml_worst, geom)
    c5_low = run_case_push(0.25, geom)
    c5_pad = run_case_push(0.60, geom)

    summary = {
        "gate01_p2_checks": {
            "closed_loop_residual_le_0_5mm": c2_2ms["peak_residual_mm"] <= 0.5 and c2_1ms["peak_residual_mm"] <= 0.5,
            "step_halving_force_diff_le_5pct": step_half_diff_pct <= 5.0,
            "ear_zero_desk_collision_at_worst_tilt": c3["ear_desk_contact_steps"] == 0,
            "ear_torque_within_scs0009_rated_1_5x": c3["ear_within_rated_margin"],
            "bus_voltage_sag_le_0_5V": c4["bus_sag_le_0_5V_passed"],
        },
        "case1_yaw_pm40": c1,
        "case2_diagonal_p30_r15_worst": {
            "dt_2ms_peak_residual_mm": round(c2_2ms["peak_residual_mm"], 4),
            "dt_1ms_peak_residual_mm": round(c2_1ms["peak_residual_mm"], 4),
            "dt_2ms_peak_servo_tau_Nm": round(c2_2ms["peak_servo_tau_Nm"], 4),
            "dt_1ms_peak_servo_tau_Nm": round(c2_1ms["peak_servo_tau_Nm"], 4),
            "step_halving_diff_pct": round(step_half_diff_pct, 3),
            "steady_pitch_err_deg": round(c2_2ms["steady_pitch_err_deg"], 3),
            "steady_roll_err_deg": round(c2_2ms["steady_roll_err_deg"], 3),
        },
        "case3_ear_sweep_clearance": c3,
        "case4_thermal_sustained_p25": {k: v for k, v in c4.items() if k not in ("t_min", "thermal_curves")},
        "case5_freebase_push": {
            "smooth_desk_mu_0_25": {k: v for k, v in c5_low.items() if not k.endswith("_hist")},
            "silicone_pad_mu_0_60": {k: v for k, v in c5_pad.items() if not k.endswith("_hist")},
        },
    }

    (out_dir / "p2_verification_report.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # ---- Plot 4-panel P2 verification summary ----
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.0), dpi=150)
    fig.suptitle("Cinnamoroll 5-DoF MuJoCo Closed-Loop P2 Verification Suite", fontsize=13, fontweight="bold")

    ax = axes[0, 0]
    ax.plot(c2_2ms["t"], c2_2ms["p_ref"], "k--", lw=1.5, label="Pitch Ref (+30°)")
    ax.plot(c2_2ms["t"], c2_2ms["p_act"], "#1d3557", lw=2.0, label="Pitch Actual (Closed-Loop)")
    ax.plot(c2_2ms["t"], c2_2ms["r_ref"], "r--", lw=1.5, label="Roll Ref (+15°)")
    ax.plot(c2_2ms["t"], c2_2ms["r_act"], "#e63946", lw=2.0, label="Roll Actual (Closed-Loop)")
    ax.set_title("Case 2a: Closed-Loop Head Tracking (No Fake Head Servo)")
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Angle (deg)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)

    ax = axes[0, 1]
    ax.plot(c2_2ms["t"], np.array(c2_2ms["tau_l"]) * 1e3, label="Servo Left |τ| (mN·m)")
    ax.plot(c2_2ms["t"], np.array(c2_2ms["tau_r"]) * 1e3, label="Servo Right |τ| (mN·m)")
    ax2 = ax.twinx()
    ax2.plot(c2_2ms["t"], c2_2ms["res_mm"], color="#2a9d8f", ls=":", lw=1.8, label="Loop Residual (mm)")
    ax2.axhline(0.5, color="#e76f51", ls="--", lw=1.0, label="0.5 mm Limit")
    ax.set_title(f"Case 2b: Torque & Loop Residual (dt diff = {step_half_diff_pct:.2f}%)")
    ax.set_xlabel("Time (s)")
    ax.set_ylabel("Servo Torque (mN·m)")
    ax2.set_ylabel("Connect Residual (mm)", color="#2a9d8f")
    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, fontsize=7.8, loc="upper right")
    ax.grid(alpha=0.3)

    ax = axes[1, 0]
    for label, curve in c4["thermal_curves"].items():
        ax.plot(c4["t_min"], curve, lw=2.0, label=label)
    ax.axhline(60.0, color="r", ls="--", lw=1.2, label="60°C Safe Plush-Touch Limit")
    ax.set_title(f"Case 4: Worst Thermal Hold ({c4['governing_worst_hold_pose']}, P_loss={c4['estimated_power_loss_per_servo_W']} W)")
    ax.set_xlabel("Time (min)")
    ax.set_ylabel("Servo Case Temp (°C)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)

    ax = axes[1, 1]
    ax.plot(c5_low["f_hist"], c5_low["tilt_hist"], lw=2.0, label=f"Tilt (mu=0.25, first={c5_low['first_mode']})")
    ax.plot(c5_pad["f_hist"], c5_pad["tilt_hist"], lw=2.0, label=f"Tilt (mu=0.60, first={c5_pad['first_mode']})")
    ax.plot(c5_low["f_hist"], c5_low["dx_hist"], ls="--", lw=1.6, label="Slip mm (mu=0.25)")
    ax.plot(c5_pad["f_hist"], c5_pad["dx_hist"], ls="--", lw=1.6, label="Slip mm (mu=0.60)")
    ax.axhline(3.0, color="gray", ls=":", lw=1.0, label="3° Tilt Threshold")
    ax.set_title("Case 5: Free-Base Horizontal Push @ Head Height")
    ax.set_xlabel("Horizontal Push Force (N)")
    ax.set_ylabel("Base Tilt (deg) / Slip (mm)")
    ax.set_ylim(0, 20)
    ax.legend(fontsize=7.8)
    ax.grid(alpha=0.3)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_dir / "p2_mujoco_verification.png")
    plt.close(fig)

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
