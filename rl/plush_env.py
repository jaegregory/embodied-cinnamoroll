"""Track B: R6 Frozen MuJoCo 4.2.0 Plush-Skin Nonlinear Drag & Low-Cost Servo Deadband Env.

Wraps the exact frozen R6 CAD MuJoCo model (`sim/verify_r6_final/r6_final.xml`) with:
  1) Exact R6 2-RUS closed-loop inverse kinematics (horn_left, horn_right)
  2) Domain-randomized stretchy plush skin drag:
       - Nonlinear cubic restoring spring: -(k1 * q + k3 * q^3)
       - Wrinkle Coulomb friction + viscous damping: -fc * tanh(qd / v0) - bv * qd
       - Yaw->Roll/Pitch fabric twist coupling
  3) Low-cost servo deadband/backlash (±1.4..2.2 deg) + 1-step (20 ms) serial latency
  4) Zero-dependency 2-layer tanh Residual MLP policy (loads from `.npz` in <1 ms)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import mujoco as mj
import numpy as np

REPO = Path(__file__).resolve().parents[1]
R6_XML = REPO / "sim" / "verify_r6_final" / "r6_final.xml"

# R6 2-RUS geometry (exact values from sim/verify_r6_final/run.py)
# Relative to yaw_platform:
#   u_joint_pitch: (0, 0, 0.077)
#   horn_left/right base: (-0.003, ±0.015, 0.015), rod length L = 0.062, r_horn = 0.020
#   head_attach_left/right (in head frame): (0.017, ±0.015, 0)
R6_HORN_X = -0.003
R6_HORN_Y = 0.015
R6_HORN_Z = 0.015
R6_UJOINT_Z = 0.077
R6_R_HORN = 0.020
R6_ROD_L = 0.062
R6_ATT_X = 0.017
R6_ATT_Y = 0.015


def r6_neck_ik(pitch: float, roll: float) -> tuple[float, float]:
    """Exact closed-form 2-RUS inverse kinematics for R6 geometry.

    MuJoCo joint axes in R6:
      - head_pitch: axis (0, -1, 0) -> positive pitch tilts +X face UP (+Z)
      - head_roll:  axis (+1, 0, 0) -> positive roll lifts +Y left side UP (+Z)
      - horn_left/right: axis (0, -1, 0) -> positive angle lifts +X horn tip UP (+Z)
    """
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)

    # Rotation R = R_y(-pitch) @ R_x(+roll) applied to head_attach = (R6_ATT_X, s*R6_ATT_Y, 0)
    out = []
    for s in (+1.0, -1.0):
        ax, ay = R6_ATT_X, s * R6_ATT_Y
        # First R_x(roll): (ax, ay*cr, ay*sr)
        y1 = ay * cr
        z1 = ay * sr
        # Next R_y(-pitch): x' = x*cp - z*sp, z' = x*sp + z*cp
        px = ax * cp - z1 * sp
        py = y1
        pz = R6_UJOINT_Z + ax * sp + z1 * cp

        # Horn tip in yaw_platform frame for horn angle th around (0, -1, 0):
        #   hx(th) = R6_HORN_X + R6_R_HORN * cos(th)
        #   hy     = s * R6_HORN_Y
        #   hz(th) = R6_HORN_Z + R6_R_HORN * sin(th)
        dx = px - R6_HORN_X
        dy = py - s * R6_HORN_Y
        dz = pz - R6_HORN_Z
        # Solve: (dx - r cos th)^2 + dy^2 + (dz - r sin th)^2 = L^2
        # => A cos th + B sin th = C
        A = 2.0 * R6_R_HORN * dx
        B = 2.0 * R6_R_HORN * dz
        C = dx * dx + dy * dy + dz * dz + R6_R_HORN * R6_R_HORN - R6_ROD_L * R6_ROD_L
        mag = math.hypot(A, B)
        if mag < 1e-9:
            out.append(0.0)
            continue
        rhs = max(-1.0, min(1.0, C / mag))
        phi = math.atan2(B, A)
        # Two branches: phi ± acos(rhs); choose branch closest to 0 (valid upright rod)
        d_ang = math.acos(rhs)
        cand1 = phi - d_ang
        cand2 = phi + d_ang
        # Wrap to [-pi, pi]
        cand1 = (cand1 + math.pi) % (2 * math.pi) - math.pi
        cand2 = (cand2 + math.pi) % (2 * math.pi) - math.pi
        th = cand1 if abs(cand1) < abs(cand2) else cand2
        out.append(max(-0.85, min(0.85, th)))
    return out[0], out[1]


@dataclass
class PlushDomainParams:
    """Physical parameters of the stretchy plush skin + low-cost servo imperfections."""

    k1_neck: np.ndarray  # [yaw, pitch, roll] linear fabric stiffness (N*m/rad)
    k3_neck: np.ndarray  # cubic fabric stiffening (N*m/rad^3)
    fc_neck: np.ndarray  # Coulomb fabric wrinkle friction (N*m)
    bv_neck: np.ndarray  # viscous fabric damping (N*m*s/rad)
    k1_ear: float        # ear fabric pull-back stiffness (N*m/rad)
    fc_ear: float        # ear fabric wrinkle friction (N*m)
    bv_ear: float        # ear damping
    coupling_yr: float   # yaw twist -> roll pull coupling (N*m/rad)
    deadband_rad: np.ndarray  # per-actuator servo deadband half-width (rad)
    delay_steps: int = 1      # 1 step = 20 ms serial bus latency

    @classmethod
    def nominal(cls) -> "PlushDomainParams":
        return cls(
            k1_neck=np.array([0.22, 0.24, 0.18]),
            k3_neck=np.array([0.35, 0.45, 0.35]),
            fc_neck=np.array([0.032, 0.030, 0.024]),
            bv_neck=np.array([0.016, 0.015, 0.012]),
            k1_ear=0.022,
            fc_ear=0.006,
            bv_ear=0.0025,
            coupling_yr=0.06,
            deadband_rad=np.deg2rad([1.8, 1.6, 1.6, 1.9, 1.9]),
            delay_steps=1,
        )

    @classmethod
    def sample(cls, rng: np.random.Generator) -> "PlushDomainParams":
        return cls(
            k1_neck=rng.uniform([0.14, 0.15, 0.12], [0.30, 0.34, 0.26]),
            k3_neck=rng.uniform([0.20, 0.25, 0.20], [0.55, 0.65, 0.55]),
            fc_neck=rng.uniform([0.018, 0.018, 0.014], [0.046, 0.044, 0.034]),
            bv_neck=rng.uniform([0.008, 0.008, 0.007], [0.024, 0.022, 0.018]),
            k1_ear=float(rng.uniform(0.014, 0.032)),
            fc_ear=float(rng.uniform(0.0035, 0.0095)),
            bv_ear=float(rng.uniform(0.0015, 0.0040)),
            coupling_yr=float(rng.uniform(-0.08, 0.08)),
            deadband_rad=np.deg2rad(rng.uniform(1.3, 2.3, size=5)),
            delay_steps=1,
        )


class ResidualPlushMLP:
    """Compact 2-layer tanh MLP + linear skip outputting 5-DoF residual angle corrections (rad).

    obs (20): [q_des(5), q_cur(5), err(5), qd_cur(5)] scaled cleanly.
    action (5): residual correction in [-0.22, +0.22] rad (~±12.6 deg) added to q_des.
    """

    OBS_DIM = 20
    HID_DIM = 32
    ACT_DIM = 5
    MAX_DELTA_RAD = math.radians(12.5)

    def __init__(self, weights: np.ndarray | None = None) -> None:
        self.shapes = [
            (self.HID_DIM, self.OBS_DIM),  # W1
            (self.HID_DIM,),               # b1
            (self.ACT_DIM, self.HID_DIM),  # W2
            (self.ACT_DIM,),               # b2
            (self.ACT_DIM, self.OBS_DIM),  # W_skip (linear residual feedforward/PID-like path)
        ]
        self.sizes = [int(np.prod(s)) for s in self.shapes]
        self.num_params = sum(self.sizes)
        if weights is None:
            self.theta = np.zeros(self.num_params, dtype=np.float64)
            # Small random init for hidden layer only; output starts near zero (safe baseline!)
            rng = np.random.default_rng(42)
            self.theta[: self.sizes[0]] = rng.normal(0.0, 0.18, size=self.sizes[0])
        else:
            self.theta = np.asarray(weights, dtype=np.float64).copy()

    def _unpack(self) -> tuple[np.ndarray, ...]:
        out = []
        off = 0
        for s, sz in zip(self.shapes, self.sizes):
            out.append(self.theta[off : off + sz].reshape(s))
            off += sz
        return tuple(out)

    @staticmethod
    def build_obs(q_des: np.ndarray, q_cur: np.ndarray, qd_cur: np.ndarray) -> np.ndarray:
        err = q_des - q_cur
        # Normalize to O(1)
        return np.concatenate([
            q_des / 0.6,
            q_cur / 0.6,
            err / 0.25,
            np.clip(qd_cur / 3.0, -2.0, 2.0),
        ])

    def act(self, q_des: np.ndarray, q_cur: np.ndarray, qd_cur: np.ndarray) -> np.ndarray:
        obs = self.build_obs(q_des, q_cur, qd_cur)
        W1, b1, W2, b2, W_skip = self._unpack()
        h = np.tanh(W1 @ obs + b1)
        raw = W2 @ h + b2 + W_skip @ obs
        return self.MAX_DELTA_RAD * np.tanh(raw)

    def save(self, path: Path, meta: dict | None = None) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(
            str(path),
            theta=self.theta,
            obs_dim=self.OBS_DIM,
            hid_dim=self.HID_DIM,
            act_dim=self.ACT_DIM,
            max_delta_rad=self.MAX_DELTA_RAD,
            meta_json=str(meta or {}),
        )

    @classmethod
    def load(cls, path: Path) -> "ResidualPlushMLP":
        data = np.load(str(path), allow_pickle=False)
        return cls(weights=data["theta"])


class R6PlushSimEnv:
    """Fast 50 Hz rollout environment backed by frozen R6 MuJoCo 4.2.0 XML."""

    JOINT_NAMES = ("neck_yaw", "head_pitch", "head_roll", "ear_left_joint", "ear_right_joint")
    Q_LOW = np.deg2rad([-25.0, -14.5, -14.5, -20.0, -20.0])
    Q_HIGH = np.deg2rad([25.0, 29.5, 14.5, 52.0, 52.0])

    def __init__(self, xml_path: Path = R6_XML) -> None:
        self.model = mj.MjModel.from_xml_path(str(xml_path))
        self.data = mj.MjData(self.model)
        self.qpos_ids = np.array([self.model.joint(n).qposadr[0] for n in self.JOINT_NAMES], dtype=int)
        self.dof_ids = np.array([self.model.joint(n).dofadr[0] for n in self.JOINT_NAMES], dtype=int)
        self.n_sub = max(1, int(round(0.02 / self.model.opt.timestep)))  # 50 Hz control, 500 Hz physics

    def reset(self, params: PlushDomainParams) -> tuple[np.ndarray, np.ndarray]:
        mj.mj_resetData(self.model, self.data)
        # Anchor torso gently on table (already resting cleanly at z=0)
        mj.mj_forward(self.model, self.data)
        self.params = params
        self.eff_ctrl = np.zeros(5, dtype=np.float64)
        self.cmd_queue = [np.zeros(5, dtype=np.float64) for _ in range(max(1, params.delay_steps + 1))]
        self.prev_delta = np.zeros(5, dtype=np.float64)
        return self.get_state()

    def get_state(self) -> tuple[np.ndarray, np.ndarray]:
        q = self.data.qpos[self.qpos_ids].copy()
        qd = self.data.qvel[self.dof_ids].copy()
        return q, qd

    def _apply_plush_drag(self) -> None:
        p = self.params
        q = self.data.qpos[self.qpos_ids]
        qd = self.data.qvel[self.dof_ids]

        tau = np.zeros(5, dtype=np.float64)
        # Neck (yaw, pitch, roll): cubic elastic fabric + wrinkle Coulomb + viscous + yaw-roll coupling
        qn, qdn = q[:3], qd[:3]
        tau[:3] = -(p.k1_neck * qn + p.k3_neck * (qn ** 3) + p.fc_neck * np.tanh(qdn / 0.08) + p.bv_neck * qdn)
        tau[2] -= p.coupling_yr * qn[0]
        # Ears (left, right): elastic ear-root stretch + friction
        qe, qde = q[3:5], qd[3:5]
        tau[3:5] = -(p.k1_ear * qe + p.fc_ear * np.tanh(qde / 0.10) + p.bv_ear * qde)

        self.data.qfrc_applied[:] = 0.0
        self.data.qfrc_applied[self.dof_ids] = tau

    def step(self, q_des: np.ndarray, delta_q: np.ndarray | None = None) -> dict:
        if delta_q is None:
            delta_q = np.zeros(5, dtype=np.float64)
        # Apply residual correction in joint space, clamp safely inside R6 limits + small margin for compensation
        cmd_q = np.clip(q_des + delta_q, self.Q_LOW - math.radians(6.0), self.Q_HIGH + math.radians(6.0))
        th_l, th_r = r6_neck_ik(float(cmd_q[1]), float(cmd_q[2]))
        raw_act = np.array([cmd_q[0], th_l, th_r, cmd_q[3], cmd_q[4]], dtype=np.float64)

        # 1-step bus latency queue
        self.cmd_queue.append(raw_act)
        delayed_act = self.cmd_queue.pop(0)

        # Low-cost servo deadband / gear backlash hysteresis
        db = self.params.deadband_rad
        for k in range(5):
            if delayed_act[k] > self.eff_ctrl[k] + db[k]:
                self.eff_ctrl[k] = delayed_act[k] - db[k]
            elif delayed_act[k] < self.eff_ctrl[k] - db[k]:
                self.eff_ctrl[k] = delayed_act[k] + db[k]

        max_res_mm = 0.0
        peak_tau = 0.0
        for _ in range(self.n_sub):
            self._apply_plush_drag()
            self.data.ctrl[:] = self.eff_ctrl
            mj.mj_step(self.model, self.data)
            r1 = np.linalg.norm(self.data.site("rod_left_top").xpos - self.data.site("head_attach_left").xpos) * 1000.0
            r2 = np.linalg.norm(self.data.site("rod_right_top").xpos - self.data.site("head_attach_right").xpos) * 1000.0
            max_res_mm = max(max_res_mm, float(r1), float(r2))
            peak_tau = max(peak_tau, float(np.max(np.abs(self.data.actuator_force))))

        q_next, qd_next = self.get_state()
        err = q_des - q_next
        delta_jerk = float(np.sum((delta_q - self.prev_delta) ** 2))
        self.prev_delta = delta_q.copy()

        # Reward: minimize tracking error (heavy weight on head gaze + ears), discourage jitter & excessive torque
        axis_w = np.array([1.2, 1.3, 1.1, 0.9, 0.9])
        track_cost = float(np.sum(axis_w * (err ** 2)))
        reward = -25.0 * track_cost - 0.18 * delta_jerk - 0.015 * float(np.sum(self.data.actuator_force ** 2))

        return {
            "q": q_next,
            "qd": qd_next,
            "err": err,
            "reward": reward,
            "res_mm": max_res_mm,
            "peak_tau": peak_tau,
        }
