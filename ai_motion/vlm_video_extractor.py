"""Track A: 2D Animation Video / Keyframes -> Streaming VLM -> 5-DoF Rhythm Primitive Extractor.

Follows the RoboMirror (arXiv:2512.23649) & SeeDo (arXiv:2410.08792) paradigm:
  Instead of brittle 2D->3D skeleton reconstruction on non-physical 2D cartoons,
  a VLM watches sampled keyframes of a 2D Cinnamoroll animation clip and outputs
  structured semantic rhythm beats (emotion, anticipation pause, head tilt,
  asymmetric ear perk, ear follow-through lag, flutter frequency), which are then
  compiled into R6 physics-safe 50 Hz trajectories.

Usage:
  1) Build the curated 5-primitive Cinnamoroll 2D-anime library (no API key needed):
       python ai_motion/vlm_video_extractor.py --build-curated

  2) Extract a brand-new primitive from ANY 2D animation clip (.mp4/.gif) or folder of PNG/JPG frames:
       GEMINI_API_KEY=... python ai_motion/vlm_video_extractor.py \\
           --input clip.mp4 --id custom_happy --label "自定义开心" --provider gemini
     (Also supports --provider openai with OPENAI_API_KEY / OPENAI_BASE_URL)
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

from schema import MotionBeat, MotionPrimitive, R6_LIMITS_DEG, compile_primitive_to_50hz, load_library, save_library

LIB_PATH = Path(__file__).resolve().parent / "primitives_library.json"

VLM_SYSTEM_PROMPT = f"""You are a Pixar/Disney character animation director and low-DoF robotics motion designer.
You will inspect chronological keyframes from a 2D Cinnamoroll cartoon animation clip.
DO NOT reconstruct 3D skeletons. Instead, understand the character's emotional intent,
Disney anticipation pauses, head turn/tilt timing, and iconic long-ear follow-through rhythm,
and distill it into 3 to 7 sequential JSON beats for a 5-DoF physical plush robot.

Hard R6 robot mechanical limits (degrees):
  yaw_deg:   {R6_LIMITS_DEG['yaw']}   (+ left, - right)
  pitch_deg: {R6_LIMITS_DEG['pitch']} (+ look up, - look down)
  roll_deg:  {R6_LIMITS_DEG['roll']}  (+ tilt right / lift left ear, - tilt left)
  ear_l_deg: {R6_LIMITS_DEG['ear_l']} (+ lift outward/up, - droop down)
  ear_r_deg: {R6_LIMITS_DEG['ear_r']} (+ lift outward/up, - droop down)

Return ONLY valid JSON matching this schema (no markdown fences):
{{
  "emotion": "short English emotion tag",
  "description": "1-sentence Chinese summary of the extracted rhythm & character cue",
  "beats": [
    {{
      "duration_s": 0.65,
      "yaw_deg": 0.0,
      "pitch_deg": 8.0,
      "roll_deg": 10.0,
      "ear_l_deg": 35.0,
      "ear_r_deg": 18.0,
      "ease": "quintic | snappy | bouncy | gentle | droopy",
      "anticipation_ms": 120,
      "ear_lag_ms": 80,
      "ear_flutter_hz": 1.6,
      "ear_flutter_amp_deg": 12.0,
      "note": "brief Chinese note for this beat"
    }}
  ]
}}
"""


def build_curated_library() -> list[MotionPrimitive]:
    """5 iconic 2D Cinnamoroll anime rhythm primitives (strictly within R6 ±25° Yaw envelope)."""
    return [
        MotionPrimitive(
            id="happy_cloud_hop",
            label_zh="☁️ 开心扑耳起飞",
            emotion="joyful",
            source="2D_anime_curated_cinnamoroll_flight",
            description="经典大耳狗起飞前蓄力：先微低头缩耳蓄力 180ms，再欢快昂头、双耳同步轻盈扑腾并带滞后回落。",
            beats=[
                MotionBeat(0.32, yaw_deg=0, pitch_deg=-8, roll_deg=-4, ear_l_deg=-10, ear_r_deg=-10,
                           ease="gentle", anticipation_ms=0, ear_lag_ms=40, note="下蹲蓄力"),
                MotionBeat(0.55, yaw_deg=6, pitch_deg=24, roll_deg=9, ear_l_deg=44, ear_r_deg=40,
                           ease="bouncy", anticipation_ms=110, ear_lag_ms=75, ear_flutter_hz=2.2, ear_flutter_amp_deg=11, note="昂头扑耳飞起"),
                MotionBeat(0.85, yaw_deg=-7, pitch_deg=21, roll_deg=-10, ear_l_deg=38, ear_r_deg=44,
                           ease="gentle", anticipation_ms=0, ear_lag_ms=85, ear_flutter_hz=2.1, ear_flutter_amp_deg=13, note="空中轻摆左右扑耳"),
                MotionBeat(0.75, yaw_deg=0, pitch_deg=8, roll_deg=3, ear_l_deg=14, ear_r_deg=12,
                           ease="quintic", anticipation_ms=0, ear_lag_ms=110, note="轻柔落地收尾"),
            ],
        ),
        MotionPrimitive(
            id="shy_peek",
            label_zh="🫣 害羞躲闪偷瞄",
            emotion="shy",
            source="2D_anime_curated_mirumi_shy",
            description="融合 Mirumi 害羞回避与大耳狗微表情：先害羞侧偏藏耳停顿，再悄悄抬头单耳试探偷看一眼。",
            beats=[
                MotionBeat(0.45, yaw_deg=-22, pitch_deg=-10, roll_deg=-12, ear_l_deg=-14, ear_r_deg=6,
                           ease="snappy", anticipation_ms=90, ear_lag_ms=90, note="害羞低头闪避"),
                MotionBeat(0.55, yaw_deg=-23, pitch_deg=-11, roll_deg=-12, ear_l_deg=-15, ear_r_deg=4,
                           ease="gentle", anticipation_ms=0, ear_lag_ms=50, note="静态停顿观察"),
                MotionBeat(0.65, yaw_deg=-6, pitch_deg=12, roll_deg=11, ear_l_deg=30, ear_r_deg=6,
                           ease="gentle", anticipation_ms=80, ear_lag_ms=110, note="悄悄回眸+单耳试探抬起"),
                MotionBeat(0.55, yaw_deg=-14, pitch_deg=-4, roll_deg=-6, ear_l_deg=4, ear_r_deg=-6,
                           ease="quintic", anticipation_ms=0, ear_lag_ms=95, note="害羞微缩收尾"),
            ],
        ),
        MotionPrimitive(
            id="curious_double_tilt",
            label_zh="❓ 好奇二连歪头",
            emotion="curious",
            source="2D_anime_curated_head_tilt",
            description="经典小狗听声辨位：右耳先警觉竖起，头向左歪 13.5° 凝视，停顿半拍后再换边歪头确认。",
            beats=[
                MotionBeat(0.28, yaw_deg=4, pitch_deg=10, roll_deg=0, ear_l_deg=10, ear_r_deg=38,
                           ease="snappy", anticipation_ms=0, ear_lag_ms=30, note="单耳先行警觉"),
                MotionBeat(0.55, yaw_deg=14, pitch_deg=14, roll_deg=13.5, ear_l_deg=36, ear_r_deg=16,
                           ease="bouncy", anticipation_ms=100, ear_lag_ms=85, note="第一次好奇左歪头"),
                MotionBeat(0.48, yaw_deg=14, pitch_deg=15, roll_deg=13.5, ear_l_deg=34, ear_r_deg=18,
                           ease="gentle", anticipation_ms=0, ear_lag_ms=60, note="定格思考半拍"),
                MotionBeat(0.62, yaw_deg=-12, pitch_deg=11, roll_deg=-13.0, ear_l_deg=14, ear_r_deg=40,
                           ease="bouncy", anticipation_ms=120, ear_lag_ms=95, ear_flutter_hz=1.4, ear_flutter_amp_deg=6, note="换边二次歪头确认"),
                MotionBeat(0.55, yaw_deg=0, pitch_deg=6, roll_deg=0, ear_l_deg=10, ear_r_deg=10,
                           ease="quintic", anticipation_ms=0, ear_lag_ms=100, note="回中"),
            ],
        ),
        MotionPrimitive(
            id="pouty_droop",
            label_zh="🥺 委屈耷拉耳朵",
            emotion="pouty",
            source="2D_anime_curated_droop",
            description="慢速沉重曲线（droopy ease）：缓缓低头、双耳沉沉垂下，轻轻左右委屈晃头后偷看一眼主人。",
            beats=[
                MotionBeat(0.85, yaw_deg=-6, pitch_deg=-13, roll_deg=-9, ear_l_deg=-18, ear_r_deg=-18,
                           ease="droopy", anticipation_ms=70, ear_lag_ms=150, note="慢慢垂耳低头"),
                MotionBeat(0.75, yaw_deg=8, pitch_deg=-12, roll_deg=8, ear_l_deg=-17, ear_r_deg=-19,
                           ease="gentle", anticipation_ms=0, ear_lag_ms=130, note="委屈轻轻摇晃"),
                MotionBeat(0.65, yaw_deg=-3, pitch_deg=-13, roll_deg=-6, ear_l_deg=-18, ear_r_deg=-17,
                           ease="droopy", anticipation_ms=0, ear_lag_ms=120, note="低头叹气"),
                MotionBeat(0.70, yaw_deg=0, pitch_deg=8, roll_deg=6, ear_l_deg=6, ear_r_deg=-4,
                           ease="gentle", anticipation_ms=100, ear_lag_ms=110, note="委屈抬眼偷看"),
            ],
        ),
        MotionPrimitive(
            id="excited_greet",
            label_zh="🎉 主人回家欢迎",
            emotion="excited",
            source="2D_anime_curated_welcome_home",
            description="识别到主人进门时的标志性欢迎：迅速抬头双耳张开，在 ±22° 内欢快左右摇摆并交替挥舞云朵耳。",
            beats=[
                MotionBeat(0.30, yaw_deg=0, pitch_deg=20, roll_deg=0, ear_l_deg=42, ear_r_deg=42,
                           ease="snappy", anticipation_ms=60, ear_lag_ms=40, note="瞬间抬头展耳"),
                MotionBeat(0.55, yaw_deg=21, pitch_deg=22, roll_deg=12, ear_l_deg=46, ear_r_deg=20,
                           ease="bouncy", anticipation_ms=0, ear_lag_ms=65, ear_flutter_hz=2.5, ear_flutter_amp_deg=10, note="左侧欢呼摇摆"),
                MotionBeat(0.55, yaw_deg=-21, pitch_deg=22, roll_deg=-12, ear_l_deg=20, ear_r_deg=46,
                           ease="bouncy", anticipation_ms=0, ear_lag_ms=65, ear_flutter_hz=2.5, ear_flutter_amp_deg=10, note="右侧欢呼摇摆"),
                MotionBeat(0.55, yaw_deg=12, pitch_deg=18, roll_deg=9, ear_l_deg=42, ear_r_deg=34,
                           ease="bouncy", anticipation_ms=0, ear_lag_ms=70, ear_flutter_hz=2.0, ear_flutter_amp_deg=9, note="余韵扑耳"),
                MotionBeat(0.60, yaw_deg=0, pitch_deg=9, roll_deg=4, ear_l_deg=18, ear_r_deg=16,
                           ease="quintic", anticipation_ms=0, ear_lag_ms=95, note="开心定格注视"),
            ],
        ),
    ]


def sample_keyframes_to_b64(input_path: Path, max_frames: int = 8) -> list[tuple[str, str]]:
    """Sample up to `max_frames` JPEG keyframes from a video/gif (via ffmpeg) or image folder."""
    frames: list[Path] = []
    tmp_dir: Path | None = None
    if input_path.is_dir():
        frames = sorted([p for p in input_path.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")])
        if len(frames) > max_frames:
            idx = [int(round(i * (len(frames) - 1) / (max_frames - 1))) for i in range(max_frames)]
            frames = [frames[i] for i in idx]
    elif input_path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
        frames = [input_path]
    else:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("ffmpeg not found in PATH. Install ffmpeg or pass a directory of PNG/JPG keyframes.")
        tmp_dir = Path(tempfile.mkdtemp(prefix="vlm_kf_"))
        cmd = [
            ffmpeg, "-y", "-i", str(input_path),
            "-vf", f"fps=2,scale=512:-2",
            "-frames:v", str(max_frames),
            str(tmp_dir / "kf_%02d.jpg"),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        frames = sorted(tmp_dir.glob("kf_*.jpg"))

    out: list[tuple[str, str]] = []
    for f in frames:
        mime = "image/png" if f.suffix.lower() == ".png" else "image/jpeg"
        out.append((mime, base64.b64encode(f.read_bytes()).decode("ascii")))
    if tmp_dir and tmp_dir.exists():
        shutil.rmtree(tmp_dir, ignore_errors=True)
    return out


def call_vlm_extract(
    keyframes: list[tuple[str, str]],
    provider: str,
    model: str,
    user_hint: str = "",
) -> dict[str, Any]:
    """Call Gemini or OpenAI-compatible VLM via stdlib urllib (zero extra SDK dependency)."""
    hint = f"Additional user hint: {user_hint}" if user_hint else "Extract the expressive rhythm faithfully."

    if provider == "gemini":
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("Missing GEMINI_API_KEY environment variable.")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        parts: list[dict[str, Any]] = [{"text": VLM_SYSTEM_PROMPT + "\n" + hint}]
        for mime, b64 in keyframes:
            parts.append({"inline_data": {"mime_type": mime, "data": b64}})
        body = {
            "contents": [{"parts": parts}],
            "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"},
        }
        req = urllib.request.Request(
            url, data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)

    if provider == "openai":
        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("Missing OPENAI_API_KEY environment variable.")
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        content: list[dict[str, Any]] = [{"type": "text", "text": hint}]
        for mime, b64 in keyframes:
            content.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
        body = {
            "model": model,
            "temperature": 0.3,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": VLM_SYSTEM_PROMPT},
                {"role": "user", "content": content},
            ],
        }
        req = urllib.request.Request(
            f"{base}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return json.loads(data["choices"][0]["message"]["content"])

    raise ValueError(f"Unsupported provider: {provider}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Track A: 2D Animation -> VLM -> 5-DoF Primitive Extractor")
    ap.add_argument("--build-curated", action="store_true", help="Generate & validate the 5 curated 2D-anime primitives")
    ap.add_argument("--input", type=Path, help="Input 2D animation video (.mp4/.gif) or folder of keyframes")
    ap.add_argument("--id", type=str, default="vlm_extracted_clip", help="Primitive ID")
    ap.add_argument("--label", type=str, default="✨ VLM 提取动作", help="Chinese display label")
    ap.add_argument("--hint", type=str, default="", help="Optional prompt hint")
    ap.add_argument("--provider", choices=["gemini", "openai"], default="gemini")
    ap.add_argument("--model", type=str, default="", help="Override model name")
    ap.add_argument("--max-frames", type=int, default=8)
    args = ap.parse_args()

    if args.build_curated:
        prims = build_curated_library()
        save_library(prims, LIB_PATH)
        print(f"SAVED_LIBRARY: {LIB_PATH} ({len(prims)} primitives)")
        for p in prims:
            traj = compile_primitive_to_50hz(p)
            deg_max = abs(traj).max(axis=0) * 180.0 / 3.141592653589793
            print(f"  - {p.id:20s} | {len(traj):3d} frames ({len(traj)/50:.2f}s) | max |deg| = {deg_max.round(1).tolist()}")
        return

    if not args.input:
        ap.error("Provide either --build-curated or --input <video_or_dir>")

    model = args.model or ("gemini-2.5-flash" if args.provider == "gemini" else "gpt-4o-mini")
    kfs = sample_keyframes_to_b64(args.input, max_frames=args.max_frames)
    print(f"Sampled {len(kfs)} keyframes from {args.input}; calling {args.provider}/{model}...")
    raw = call_vlm_extract(kfs, provider=args.provider, model=model, user_hint=args.hint)

    prim = MotionPrimitive.from_dict({
        "id": args.id,
        "label_zh": args.label,
        "emotion": raw.get("emotion", "expressive"),
        "source": f"vlm:{args.provider}:{model}:{args.input.name}",
        "description": raw.get("description", ""),
        "beats": raw.get("beats", []),
    })
    traj = compile_primitive_to_50hz(prim)
    existing = list(load_library(LIB_PATH).values()) if LIB_PATH.exists() else []
    existing = [p for p in existing if p.id != prim.id] + [prim]
    save_library(existing, LIB_PATH)
    print(f"EXTRACTED & SAVED: {prim.id} ({len(prim.beats)} beats, {len(traj)/50:.2f}s) -> {LIB_PATH}")


if __name__ == "__main__":
    main()
