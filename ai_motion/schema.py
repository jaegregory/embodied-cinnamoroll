"""Track A: Semantic-Sequence Alignment Schema & Physics-Safe 5-DoF Compiler.

Inspired by:
  - Apple ELEGNT (arXiv:2501.12493): anticipation, ease curves, attention timing
  - RoboMirror (arXiv:2512.23649): understand intent before imitating (no brittle 3D skeleton)
  - SeeDo (arXiv:2410.08792): keyframe semantic action decomposition via VLM

Converts high-level VLM-extracted 2D cartoon beats (emotion, anticipation pause,
head/ear targets, ear follow-through lag, flutter) into deterministic 50 Hz
5-DoF joint trajectories strictly bounded to the R6 frozen mechanical envelope.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

# R6 frozen safe mechanical envelope (handoff/V1_CAD_FREEZE.md)
R6_LIMITS_DEG = {
    "yaw": (-25.0, 25.0),
    "pitch": (-14.5, 29.5),
    "roll": (-14.5, 14.5),
    "ear_l": (-20.0, 52.0),
    "ear_r": (-20.0, 52.0),
}
MAX_EAR_SLEW_RAD_S = 2.8  # Gate-02 Q1: keeps SCS0009 dynamic peak well under 0.049 N*m
MAX_HEAD_SLEW_RAD_S = 3.2


@dataclass
class MotionBeat:
    """One semantic beat extracted from a 2D animation clip or authored rhythm."""

    duration_s: float
    yaw_deg: float = 0.0
    pitch_deg: float = 4.0
    roll_deg: float = 0.0
    ear_l_deg: float = 8.0
    ear_r_deg: float = 8.0
    ease: str = "quintic"  # quintic | snappy | bouncy | gentle | droopy
    anticipation_ms: float = 0.0  # brief opposite dip/pause before main move
    ear_lag_ms: float = 70.0  # cartoon secondary-motion follow-through
    ear_flutter_hz: float = 0.0
    ear_flutter_amp_deg: float = 0.0
    note: str = ""

    def clamp_r6(self) -> "MotionBeat":
        def _c(val: float, key: str) -> float:
            lo, hi = R6_LIMITS_DEG[key]
            return float(max(lo, min(hi, val)))

        return MotionBeat(
            duration_s=max(0.12, min(5.0, float(self.duration_s))),
            yaw_deg=_c(self.yaw_deg, "yaw"),
            pitch_deg=_c(self.pitch_deg, "pitch"),
            roll_deg=_c(self.roll_deg, "roll"),
            ear_l_deg=_c(self.ear_l_deg, "ear_l"),
            ear_r_deg=_c(self.ear_r_deg, "ear_r"),
            ease=self.ease if self.ease in ("quintic", "snappy", "bouncy", "gentle", "droopy") else "quintic",
            anticipation_ms=max(0.0, min(400.0, float(self.anticipation_ms))),
            ear_lag_ms=max(0.0, min(250.0, float(self.ear_lag_ms))),
            ear_flutter_hz=max(0.0, min(3.2, float(self.ear_flutter_hz))),
            ear_flutter_amp_deg=max(0.0, min(24.0, float(self.ear_flutter_amp_deg))),
            note=str(self.note),
        )


@dataclass
class MotionPrimitive:
    """Complete expressive primitive ready for MuJoCo & hardware playback."""

    id: str
    label_zh: str
    emotion: str
    source: str
    description: str
    beats: list[MotionBeat] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label_zh": self.label_zh,
            "emotion": self.emotion,
            "source": self.source,
            "description": self.description,
            "beats": [asdict(b.clamp_r6()) for b in self.beats],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "MotionPrimitive":
        beats = [MotionBeat(**b).clamp_r6() for b in d.get("beats", [])]
        return cls(
            id=str(d["id"]),
            label_zh=str(d.get("label_zh", d["id"])),
            emotion=str(d.get("emotion", "neutral")),
            source=str(d.get("source", "curated")),
            description=str(d.get("description", "")),
            beats=beats,
        )


def _ease_curve(u: float, kind: str) -> float:
    u = max(0.0, min(1.0, u))
    if kind == "snappy":
        # Fast out, gentle settle (cubic ease-out mixed with quintic)
        return 1.0 - (1.0 - u) ** 3
    if kind == "bouncy":
        # Gentle cartoon overshoot (max ~1.08, smoothly returns to 1.0)
        q = u * u * u * (10.0 - 15.0 * u + 6.0 * u * u)
        return q + 0.09 * math.sin(math.pi * u) * math.sin(2.0 * math.pi * u)
    if kind == "gentle":
        return 0.5 - 0.5 * math.cos(math.pi * u)
    if kind == "droopy":
        # Slow start, soft heavy sag
        return u * u * (2.0 - u * u)
    # Default C2 quintic (zero velocity & zero acceleration at endpoints)
    return u * u * u * (10.0 - 15.0 * u + 6.0 * u * u)


def compile_primitive_to_50hz(
    primitive: MotionPrimitive,
    start_pose_rad: tuple[float, float, float, float, float] = (0.0, math.radians(4.0), 0.0, math.radians(8.0), math.radians(8.0)),
    hz: float = 50.0,
) -> np.ndarray:
    """Compile a MotionPrimitive into a physics-safe (N, 5) trajectory in radians.

    Columns: [yaw, pitch, roll, ear_left, ear_right].
    Applies Disney anticipation, cartoon ear follow-through lag, flutter overlay,
    hard R6 bounds, and per-axis slew-rate limiting so VLM outputs can never spike torques.
    """
    dt = 1.0 / hz
    beats = [b.clamp_r6() for b in primitive.beats]
    if not beats:
        return np.array([start_pose_rad], dtype=np.float64)

    raw_frames: list[np.ndarray] = []
    cur = np.array(start_pose_rad, dtype=np.float64)

    for beat in beats:
        tgt = np.deg2rad([beat.yaw_deg, beat.pitch_deg, beat.roll_deg, beat.ear_l_deg, beat.ear_r_deg])
        # 1) Optional anticipation micro-pause / opposite dip (Disney animation principle)
        ant_s = beat.anticipation_ms / 1000.0
        n_ant = int(round(ant_s * hz))
        if n_ant > 0:
            delta = tgt - cur
            # Dip 12% opposite on pitch/roll/ears, hold yaw for anticipation
            dip = cur.copy()
            dip[1] -= 0.14 * delta[1]
            dip[2] -= 0.12 * delta[2]
            dip[3] -= 0.14 * delta[3]
            dip[4] -= 0.14 * delta[4]
            for k in range(n_ant):
                s = math.sin(math.pi * (k + 1) / (n_ant + 1))
                raw_frames.append(cur + s * (dip - cur))

        # 2) Main expressive beat with ear follow-through phase lag + optional flutter
        n_steps = max(2, int(round(beat.duration_s * hz)))
        lag_frac = min(0.45, (beat.ear_lag_ms / 1000.0) / max(0.12, beat.duration_s))
        for k in range(n_steps):
            u = (k + 1) / n_steps
            sh = _ease_curve(u, beat.ease)
            # Delayed secondary motion for ears
            u_ear = max(0.0, min(1.0, (u - lag_frac) / max(0.2, 1.0 - lag_frac)))
            se = _ease_curve(u_ear, beat.ease)

            pose = cur.copy()
            pose[0:3] = cur[0:3] + sh * (tgt[0:3] - cur[0:3])
            pose[3:5] = cur[3:5] + se * (tgt[3:5] - cur[3:5])

            if beat.ear_flutter_hz > 0.0 and beat.ear_flutter_amp_deg > 0.0:
                t_local = k * dt
                env = math.sin(math.pi * u)  # fade in/out cleanly
                amp = math.radians(beat.ear_flutter_amp_deg) * env
                # Slight left/right asymmetry (0.35 rad phase) feels organic, not robotic
                pose[3] += amp * math.sin(2.0 * math.pi * beat.ear_flutter_hz * t_local)
                pose[4] += amp * math.sin(2.0 * math.pi * beat.ear_flutter_hz * t_local + 0.35)
            raw_frames.append(pose)

        cur = tgt.copy()

    traj = np.asarray(raw_frames, dtype=np.float64)

    # 3) Strict R6 safety box & slew-rate filter (protects SCS0009 / STS3032)
    bounds_rad = np.deg2rad([
        R6_LIMITS_DEG["yaw"],
        R6_LIMITS_DEG["pitch"],
        R6_LIMITS_DEG["roll"],
        R6_LIMITS_DEG["ear_l"],
        R6_LIMITS_DEG["ear_r"],
    ])
    max_step = np.array([
        MAX_HEAD_SLEW_RAD_S * dt,
        MAX_HEAD_SLEW_RAD_S * dt,
        MAX_HEAD_SLEW_RAD_S * dt,
        MAX_EAR_SLEW_RAD_S * dt,
        MAX_EAR_SLEW_RAD_S * dt,
    ])

    safe = np.empty_like(traj)
    prev = np.array(start_pose_rad, dtype=np.float64)
    for i in range(len(traj)):
        clipped = np.clip(traj[i], bounds_rad[:, 0], bounds_rad[:, 1])
        step = np.clip(clipped - prev, -max_step, max_step)
        prev = prev + step
        safe[i] = prev
    return safe


def load_library(path: Path) -> dict[str, MotionPrimitive]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {item["id"]: MotionPrimitive.from_dict(item) for item in raw.get("primitives", [])}


def save_library(primitives: list[MotionPrimitive], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": "1.0-r6",
        "r6_limits_deg": R6_LIMITS_DEG,
        "primitives": [p.to_dict() for p in primitives],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
