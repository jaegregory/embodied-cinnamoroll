"""Phase 2 First-Priority Engineering Verification for Cinnamoroll (玉桂狗) 5-DoF Neck.

Computes and overlays on one diagnostic figure:
1. Exact 3D nonlinear Inverse Kinematics (2-RUS parallel neck with central U-joint)
   across combined Pitch [-20°, +35°] x Roll [-20°, +20°].
2. Dead-center proximity (effective servo lever arm ratio) and ball-joint swing angle.
3. Peak pushrod forces & exact servo shaft torques under Cinnamoroll head + 2 big ears
   (nominal 0.24 kg and worst-case 0.30 kg + plush spring torque + dynamic acceleration).
4. Near-field gaze elevation overlay (d = 0.35 m .. 1.20 m, desk eye height 0.50 m)
   comparing neutral_face_tilt = 0° vs +15°, plus monocular eye parallax.
5. Quasi-static tip-over & desk-slip safety margin for a 200 mm seated Cinnamoroll base.

All assumptions are explicitly tagged as [ASSUMED] or [DERIVED] per ADR-001 & GATE-01.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


@dataclass(frozen=True)
class NeckGeometry:
    """2-RUS parallel neck with central U-joint at origin O=(0,0,0) in Yaw frame {B}.

    Frame {B}: +x forward, +y left, +z up.
    U-joint: outer pitch axis = +y (pitch_up > 0 rotates by -pitch_up around +y),
             inner roll axis = rotated +x (roll_right > 0 lifts left ear +y up).
    Rod ends: M2/M2.5 fish-eye bearings mounted with bore axis along local y-axis,
              so Pitch rotation is free around the pin and ball misalignment is only
              the lateral out-of-plane angle (limit <= 20 deg).
    """
    a_mm: float = 18.0          # Upper rod-end forward offset (+x)
    b_mm: float = 18.0          # Upper rod-end lateral offset (±y)
    h_u_mm: float = 0.0         # Upper rod-end height above U-joint center
    r_horn_mm: float = 20.0     # Servo horn effective radius
    h_servo_mm: float = 44.0    # Servo shaft depth below U-joint center (-z)
    rod_len_mm: float = 44.0    # Fixed pushrod length (= h_servo + h_u at neutral)
    horn_limit_deg: float = 60.0          # Mechanical servo horn travel limit
    rod_end_misalign_limit_deg: float = 20.0  # Fish-eye lateral misalignment limit (Y-bore)


@dataclass(frozen=True)
class CinnamorollLoadSpec:
    """Head + 2 big ears mass/inertia & plush resistance assumptions [ASSUMED]."""
    head_mass_nominal_kg: float = 0.24   # Head shell+camera+plush (0.16) + 2 ears+micro-drives (0.08)
    head_mass_worst_kg: float = 0.30     # Worst-case heavy plush + cable harness + margin
    cg_x_mm: float = 12.0                # Forward CG offset (face/camera/snout bias)
    cg_z_mm: float = 38.0                # CG height above central U-joint center
    I_pitch_kgm2: float = 0.0010         # Pitch inertia (larger than generic due to ears/head width)
    I_roll_kgm2: float = 0.0014          # Roll inertia (dominant due to Cinnamoroll lateral big ears!)
    alpha_pitch_rads2: float = 18.0      # Dynamic peak pitch acceleration
    alpha_roll_rads2: float = 15.0       # Dynamic peak roll acceleration
    plush_resist_nm: float = 0.025       # Collar plush + cable harness resisting torque at extreme pose
    eye_height_m: float = 0.155          # Cinnamoroll eye height above desk (200 mm total seated height)
    eye_lateral_offset_m: float = 0.024  # Single-eye camera lateral offset from centerline
    human_eye_height_m: float = 0.500    # Seated human eye height above desk
    neutral_face_tilt_deg: float = 15.0  # Built-in upward face pitch bias


def rot_y(rad: float) -> np.ndarray:
    c, s = math.cos(rad), math.sin(rad)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=float)


def rot_x(rad: float) -> np.ndarray:
    c, s = math.cos(rad), math.sin(rad)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=float)


def solve_side_ik(
    P: np.ndarray,
    S: np.ndarray,
    r_horn: float,
    rod_len: float,
) -> tuple[bool, float, np.ndarray, np.ndarray, float, float]:
    """Exact 3D IK for one servo horn rotating in x-z plane around y-axis.

    Returns: (ok, theta_rad, Q, u_rod, lever_arm_m, ball_swing_deg)
    """
    d = P - S
    dx, dy, dz = float(d[0]), float(d[1]), float(d[2])
    R = math.hypot(dx, dz)
    if R < 1e-9:
        return False, float("nan"), np.zeros(3), np.zeros(3), 0.0, 999.0

    rhs = (dx * dx + dy * dy + dz * dz + r_horn * r_horn - rod_len * rod_len) / (2.0 * r_horn)
    ratio = rhs / R
    if abs(ratio) > 1.0:
        return False, float("nan"), np.zeros(3), np.zeros(3), 0.0, 999.0

    gamma = math.atan2(dz, dx)
    delta = math.acos(max(-1.0, min(1.0, ratio)))
    # Choose the forward-pointing horn branch closest to theta = 0 (neutral horizontal forward)
    cands = [gamma + delta, gamma - delta]
    cands = [math.atan2(math.sin(t), math.cos(t)) for t in cands]
    theta = min(cands, key=lambda t: abs(t))

    Q = S + np.array([r_horn * math.cos(theta), 0.0, r_horn * math.sin(theta)], dtype=float)
    vec = P - Q
    norm = float(np.linalg.norm(vec))
    if abs(norm - rod_len) > 1e-4:
        return False, float("nan"), Q, np.zeros(3), 0.0, 999.0
    u_rod = vec / norm

    # Exact torque lever arm of rod force about servo y-axis: ((Q - S) x u_rod) · e_y
    r_vec = Q - S
    lever_arm = float(np.cross(r_vec, u_rod)[1])

    # Lower fish-eye rod-end lateral misalignment relative to servo pin axis e_y = [0, 1, 0]
    # Rod is nominal in x-z plane (perp to e_y), so misalignment = asin(|u_rod · e_y|)
    lower_misalign_deg = math.degrees(math.asin(max(-1.0, min(1.0, abs(float(u_rod[1]))))))
    return True, theta, Q, u_rod, lever_arm, lower_misalign_deg


def evaluate_pose(
    pitch_up_deg: float,
    roll_deg: float,
    geom: NeckGeometry,
    load: CinnamorollLoadSpec,
    head_mass_kg: float,
) -> dict:
    phi = math.radians(pitch_up_deg)
    psi = math.radians(roll_deg)

    # U-joint rotation: outer pitch about +y by -phi (positive = look UP), inner roll about +x by +psi
    R_p = rot_y(-phi)
    R_head = R_p @ rot_x(psi)

    a = geom.a_mm * 1e-3
    b = geom.b_mm * 1e-3
    hu = geom.h_u_mm * 1e-3
    rh = geom.r_horn_mm * 1e-3
    hs = geom.h_servo_mm * 1e-3
    L = geom.rod_len_mm * 1e-3

    P_L = R_head @ np.array([a, +b, hu])
    P_R = R_head @ np.array([a, -b, hu])
    # Servo shafts positioned so neutral theta=0 places horn tips directly beneath (a, ±b)
    S_L = np.array([a - rh, +b, -hs])
    S_R = np.array([a - rh, -b, -hs])

    ok_L, th_L, Q_L, u_L, arm_L, swing_L = solve_side_ik(P_L, S_L, rh, L)
    ok_R, th_R, Q_R, u_R, arm_R, swing_R = solve_side_ik(P_R, S_R, rh, L)

    if not (ok_L and ok_R):
        return {"reachable": False}

    # Upper fish-eye rod-end lateral misalignment relative to head pin axis (head y-axis)
    head_y = R_head @ np.array([0.0, 1.0, 0.0])
    upper_misalign_L = math.degrees(math.asin(max(-1.0, min(1.0, abs(float(np.dot(u_L, head_y)))))))
    upper_misalign_R = math.degrees(math.asin(max(-1.0, min(1.0, abs(float(np.dot(u_R, head_y)))))))
    max_ball_swing = max(swing_L, swing_R, upper_misalign_L, upper_misalign_R)
    max_horn_deg = max(abs(math.degrees(th_L)), abs(math.degrees(th_R)))

    # Instantaneous U-joint active axes in {B}
    e_pitch = np.array([0.0, 1.0, 0.0])  # Note: positive torque about +y pitches nose DOWN
    e_roll = R_p @ np.array([1.0, 0.0, 0.0])

    # Moment-transfer matrix J_M from rod axial forces [F_L, F_R] to U-joint generalized torques
    M_L = np.cross(P_L, u_L)
    M_R = np.cross(P_R, u_R)
    J_M = np.array([
        [float(np.dot(M_L, e_pitch)), float(np.dot(M_R, e_pitch))],
        [float(np.dot(M_L, e_roll)),  float(np.dot(M_R, e_roll))],
    ], dtype=float)

    det_J = float(np.linalg.det(J_M))
    if abs(det_J) < 1e-8 or abs(arm_L) < 1e-6 or abs(arm_R) < 1e-6:
        return {"reachable": False}

    # Gravity torque about O: r_cg x (m * g_vec)
    r_cg = R_head @ np.array([load.cg_x_mm * 1e-3, 0.0, load.cg_z_mm * 1e-3])
    M_grav = np.cross(r_cg, np.array([0.0, 0.0, -head_mass_kg * 9.81]))
    # Actuators must supply -M_grav to hold static equilibrium
    tau_hold_pitch = -float(np.dot(M_grav, e_pitch))
    tau_hold_roll = -float(np.dot(M_grav, e_roll))

    # Worst-case dynamic + plush/cable torque (sign-aligned to maximize peak rod/servo load)
    dyn_p = load.I_pitch_kgm2 * load.alpha_pitch_rads2 + load.plush_resist_nm
    dyn_r = load.I_roll_kgm2 * load.alpha_roll_rads2 + load.plush_resist_nm

    peak_servo_tau_nm = 0.0
    peak_rod_force_n = 0.0
    for sp in (-1.0, 1.0):
        for sr in (-1.0, 1.0):
            req = np.array([tau_hold_pitch + sp * dyn_p, tau_hold_roll + sr * dyn_r])
            F_LR = np.linalg.solve(J_M, req)
            tau_sL = abs(float(F_LR[0]) * arm_L)
            tau_sR = abs(float(F_LR[1]) * arm_R)
            peak_servo_tau_nm = max(peak_servo_tau_nm, tau_sL, tau_sR)
            peak_rod_force_n = max(peak_rod_force_n, abs(float(F_LR[0])), abs(float(F_LR[1])))

    # Static holding servo torque (for thermal dissipation baseline)
    F_hold = np.linalg.solve(J_M, np.array([tau_hold_pitch, tau_hold_roll]))
    hold_servo_tau_nm = max(abs(float(F_hold[0]) * arm_L), abs(float(F_hold[1]) * arm_R))

    min_lever_ratio = min(abs(arm_L), abs(arm_R)) / rh
    within_limits = (
        max_horn_deg <= geom.horn_limit_deg
        and max_ball_swing <= geom.rod_end_misalign_limit_deg
        and min_lever_ratio >= 0.50
    )

    return {
        "reachable": True,
        "within_limits": within_limits,
        "theta_L_deg": math.degrees(th_L),
        "theta_R_deg": math.degrees(th_R),
        "max_horn_deg": max_horn_deg,
        "max_ball_swing_deg": max_ball_swing,
        "min_lever_ratio": min_lever_ratio,
        "hold_servo_tau_nm": hold_servo_tau_nm,
        "peak_servo_tau_nm": peak_servo_tau_nm,
        "peak_rod_force_n": peak_rod_force_n,
    }


def compute_tip_over_and_slip(
    total_mass_kg: float = 0.72,
    base_front_margin_m: float = 0.052,   # Seated Cinnamoroll elliptical base depth ~104 mm
    push_height_m: float = 0.180,         # Head-top horizontal push height
    mu_desk_values: tuple[float, ...] = (0.20, 0.35, 0.60),
) -> dict:
    """Quasi-static tip-over vs slip safety check (GPT GATE-01 Blind Spot #2)."""
    weight_n = total_mass_kg * 9.81
    f_tip_n = weight_n * (base_front_margin_m / push_height_m)
    slip = {f"mu_{mu:.2f}": round(mu * weight_n, 2) for mu in mu_desk_values}
    return {
        "total_mass_kg": total_mass_kg,
        "base_front_margin_mm": base_front_margin_m * 1e3,
        "push_height_mm": push_height_m * 1e3,
        "critical_tip_force_N": round(f_tip_n, 2),
        "critical_slip_forces_N": slip,
        "note": "With silicone anti-slip pad (mu>=0.60), tipping occurs before slipping; lowering CG & widening base >110 mm improves margin.",
    }


def main() -> None:
    out_dir = Path(__file__).resolve().parent / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)

    geom = NeckGeometry()
    load = CinnamorollLoadSpec()

    pitches = np.linspace(-20.0, 35.0, 111)   # 0.5 deg grid
    rolls = np.linspace(-20.0, 20.0, 81)      # 0.5 deg grid
    P_grid, R_grid = np.meshgrid(pitches, rolls, indexing="ij")

    shape = P_grid.shape
    feasible = np.zeros(shape, dtype=float)
    lever_ratio = np.full(shape, np.nan)
    ball_swing = np.full(shape, np.nan)
    peak_tau_nom = np.full(shape, np.nan)
    peak_tau_worst = np.full(shape, np.nan)
    hold_tau_worst = np.full(shape, np.nan)
    peak_rod_worst = np.full(shape, np.nan)

    for i, p in enumerate(pitches):
        for j, r in enumerate(rolls):
            res_n = evaluate_pose(p, r, geom, load, load.head_mass_nominal_kg)
            res_w = evaluate_pose(p, r, geom, load, load.head_mass_worst_kg)
            if res_n["reachable"] and res_w["reachable"]:
                feasible[i, j] = 1.0 if res_w["within_limits"] else 0.5
                lever_ratio[i, j] = res_w["min_lever_ratio"]
                ball_swing[i, j] = res_w["max_ball_swing_deg"]
                peak_tau_nom[i, j] = res_n["peak_servo_tau_nm"]
                peak_tau_worst[i, j] = res_w["peak_servo_tau_nm"]
                hold_tau_worst[i, j] = res_w["hold_servo_tau_nm"]
                peak_rod_worst[i, j] = res_w["peak_rod_force_n"]

    # Extract stats inside Gate-01 target box: Pitch [-15, +30], Roll [-15, +15]
    in_box = (P_grid >= -15.0) & (P_grid <= 30.0) & (R_grid >= -15.0) & (R_grid <= 15.0)
    box_all_feasible = bool(np.all(feasible[in_box] == 1.0))
    box_min_lever = float(np.nanmin(lever_ratio[in_box]))
    box_max_swing = float(np.nanmax(ball_swing[in_box]))
    box_max_tau_nom = float(np.nanmax(peak_tau_nom[in_box]))
    box_max_tau_worst = float(np.nanmax(peak_tau_worst[in_box]))
    box_max_hold_worst = float(np.nanmax(hold_tau_worst[in_box]))
    box_max_rod_worst = float(np.nanmax(peak_rod_worst[in_box]))

    # Near-field gaze analysis (0.35 m .. 1.20 m)
    dists = np.linspace(0.35, 1.20, 86)
    dz_eye = load.human_eye_height_m - load.eye_height_m
    req_elev_deg = np.degrees(np.arctan2(dz_eye, dists))
    parallax_deg = np.degrees(np.arctan2(load.eye_lateral_offset_m, dists))

    # Required neck pitch with 0° neutral vs +15° neutral face tilt
    req_pitch_bias0 = req_elev_deg
    req_pitch_bias15 = req_elev_deg - load.neutral_face_tilt_deg

    # Servo reference benchmarks (stall torque -> conservative usable continuous/dynamic torque)
    # Gate-01 requires >=1.5x margin at operating voltage/speed (NOT stall-only signoff!)
    sts3032_stall_nm = 4.5 * 0.0980665   # ~0.441 N·m @6V
    scs0009_stall_nm = 2.3 * 0.0980665   # ~0.226 N·m @6V

    report = {
        "geometry_mm": asdict(geom),
        "load_assumptions": asdict(load),
        "target_workspace_deg": {"pitch_up": [-15.0, 30.0], "roll": [-15.0, 15.0]},
        "target_box_results": {
            "all_points_within_mechanical_limits": box_all_feasible,
            "min_lever_arm_ratio": round(box_min_lever, 3),
            "max_ball_joint_swing_deg": round(box_max_swing, 2),
            "peak_rod_force_worst_N": round(box_max_rod_worst, 2),
            "hold_servo_torque_worst_Nm": round(box_max_hold_worst, 4),
            "peak_servo_torque_nominal_Nm": round(box_max_tau_nom, 4),
            "peak_servo_torque_worst_Nm": round(box_max_tau_worst, 4),
            "required_torque_with_1_5x_margin_Nm": round(box_max_tau_worst * 1.5, 4),
            "sts3032_stall_Nm_ref_only": round(sts3032_stall_nm, 4),
            "scs0009_stall_Nm_ref_only": round(scs0009_stall_nm, 4),
        },
        "near_field_gaze": {
            "eye_height_m": load.eye_height_m,
            "human_eye_height_m": load.human_eye_height_m,
            "required_elevation_at_0_35m_deg": round(float(req_elev_deg[0]), 2),
            "required_elevation_at_0_60m_deg": round(float(np.degrees(math.atan2(dz_eye, 0.60))), 2),
            "required_elevation_at_1_20m_deg": round(float(req_elev_deg[-1]), 2),
            "neck_pitch_needed_at_0_35m_with_0deg_bias": round(float(req_pitch_bias0[0]), 2),
            "neck_pitch_needed_at_0_35m_with_15deg_bias": round(float(req_pitch_bias15[0]), 2),
            "monocular_parallax_at_0_35m_deg": round(float(parallax_deg[0]), 2),
            "monocular_parallax_at_1_20m_deg": round(float(parallax_deg[-1]), 2),
        },
        "tip_over_and_slip": compute_tip_over_and_slip(),
    }

    report_path = out_dir / "neck_feasibility_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- Plotting: 3-panel engineering diagnostic overlay ----
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "DejaVu Sans", "Arial"]
    plt.rcParams["axes.unicode_minus"] = False

    fig, axes = plt.subplots(1, 3, figsize=(17.5, 5.6), dpi=160)
    fig.suptitle(
        "Cinnamoroll (玉桂狗) 2-RUS Parallel Neck: Feasibility, Dead-Center, Torque & Near-Field Gaze Overlay",
        fontsize=12.5,
        fontweight="bold",
    )

    # Panel 1: Combined Pitch-Roll Reachability + Peak Servo Torque + Gaze Elevation Lines
    ax = axes[0]
    tmax_mnm = float(np.nanmax(peak_tau_worst[in_box])) * 1000.0
    cf = ax.contourf(
        R_grid, P_grid, peak_tau_worst * 1000.0,
        levels=np.linspace(30, max(110, math.ceil(tmax_mnm / 10.0) * 10.0 + 20), 19),
        cmap="viridis", extend="max"
    )
    cbar = fig.colorbar(cf, ax=ax, pad=0.02)
    cbar.set_label("Worst-Case Peak Servo Torque (mN·m)")

    # Shade points violating limits (misalignment > 20° or horn > 60° or lever < 0.50)
    if np.any(feasible < 1.0):
        ax.contour(R_grid, P_grid, feasible, levels=[0.75], colors=["#ff4444"], linewidths=2.0, linestyles="--")
    # Target workspace box
    rect_r = [-15, 15, 15, -15, -15]
    rect_p = [-15, -15, 30, 30, -15]
    ax.plot(rect_r, rect_p, color="white", lw=2.2, label="Gate-01 Target Box (P:-15/+30°, R:±15°)")

    # Overlay near-field gaze required neck pitch at d=0.35m (bias=0° vs bias=15°)
    ax.axhline(req_pitch_bias0[0], color="#ff6b6b", ls=":", lw=1.8, label=f"0.35m Gaze w/ 0° face bias ({req_pitch_bias0[0]:.1f}° > 30°!)")
    ax.axhline(req_pitch_bias15[0], color="#00f5d4", ls="-.", lw=1.8, label=f"0.35m Gaze w/ +15° face bias ({req_pitch_bias15[0]:.1f}° OK)")
    ax.axhline(req_pitch_bias15[-1], color="#fee440", ls="-.", lw=1.5, label=f"1.20m Gaze w/ +15° face bias ({req_pitch_bias15[-1]:.1f}° OK)")

    ax.set_title("1) Worst-Case Servo Torque & Gaze Overlay (V1 Opt)")
    ax.set_xlabel("Neck Roll (deg, + = tilt right)")
    ax.set_ylabel("Neck Pitch (deg, + = look up)")
    ax.legend(loc="lower right", fontsize=7.5, framealpha=0.88)
    ax.grid(alpha=0.25)

    # Panel 2: Dead-Center Proximity (Min Lever Arm Ratio) & Y-Bore Rod-End Misalignment Contours
    ax = axes[1]
    cf2 = ax.contourf(
        R_grid, P_grid, lever_ratio,
        levels=np.linspace(0.50, 1.00, 11), cmap="plasma", extend="both"
    )
    cbar2 = fig.colorbar(cf2, ax=ax, pad=0.02)
    cbar2.set_label("Min Effective Lever Arm Ratio (1.0 = optimal)")

    cs_sw = ax.contour(R_grid, P_grid, ball_swing, levels=[5, 10, 15, 18, 20], colors="white", linewidths=1.2)
    ax.clabel(cs_sw, fmt="%.0f°", fontsize=8)
    ax.plot(rect_r, rect_p, color="#00f5d4", lw=2.2, label="Target Box (100% Feasible)")
    ax.set_title("2) Dead-Center Margin & Y-Bore Misalignment (white)")
    ax.set_xlabel("Neck Roll (deg)")
    ax.set_ylabel("Neck Pitch (deg)")
    ax.legend(loc="lower right", fontsize=8)
    ax.grid(alpha=0.25)

    # Panel 3: Distance vs Required Neck Pitch + Monocular Eye Parallax
    ax = axes[2]
    ax.plot(dists, req_pitch_bias0, color="#e63946", lw=2.2, label="Neck Pitch Needed (0° neutral face)")
    ax.plot(dists, req_pitch_bias15, color="#1d3557", lw=2.4, label="Neck Pitch Needed (+15° neutral face)")
    ax.axhspan(-15.0, 30.0, color="#a8dadc", alpha=0.35, label="Neck Pitch Range [-15°, +30°]")
    ax.axhline(30.0, color="#457b9d", ls="--", lw=1.2)
    ax.set_xlabel("Horizontal Distance to Human d (m)")
    ax.set_ylabel("Required Neck Pitch (deg)")
    ax.set_title("3) Near-Field Gaze Coverage & Eye Parallax")
    ax.set_ylim(-5, 50)
    ax.grid(alpha=0.3)

    ax2 = ax.twinx()
    ax2.plot(dists, parallax_deg, color="#f4a261", ls=":", lw=2.0, label="Single-Eye Parallax (24mm offset)")
    ax2.set_ylabel("Monocular Parallax Error (deg)", color="#e76f51")
    ax2.set_ylim(0, 6)

    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, loc="upper right", fontsize=7.6)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig_path = out_dir / "cinnamoroll_neck_feasibility_map.png"
    fig.savefig(fig_path)
    plt.close(fig)

    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nSAVED_FIGURE: {fig_path}")
    print(f"SAVED_REPORT: {report_path}")


if __name__ == "__main__":
    main()
