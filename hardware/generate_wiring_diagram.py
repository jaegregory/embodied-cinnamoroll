"""Generate Gate-02 System Electrical, Power & Signal Wiring Architecture Diagram."""

from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch


def box(ax, x, y, w, h, title, sub, fc="#f8fafc", ec="#334155", tc="#0f172a", lw=1.6):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.18,rounding_size=0.35", fc=fc, ec=ec, lw=lw)
    ax.add_patch(p)
    ax.text(x + w / 2, y + h * 0.65, title, ha="center", va="center", fontsize=8.8, fontweight="bold", color=tc)
    ax.text(x + w / 2, y + h * 0.28, sub, ha="center", va="center", fontsize=7.0, color="#334155")


def arrow(ax, x1, y1, x2, y2, label="", color="#1e293b", lw=1.6, ls="-", rad=0.0):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle="-|>", mutation_scale=12,
        color=color, lw=lw, linestyle=ls,
        connectionstyle=f"arc3,rad={rad}",
    )
    ax.add_patch(arr)
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2 + 0.22
        ax.text(mx, my, label, ha="center", va="center", fontsize=6.6, color=color,
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85))


def main() -> None:
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "DejaVu Sans", "Arial"]
    fig, ax = plt.subplots(figsize=(15.5, 8.2), dpi=160)
    ax.set_xlim(0, 24)
    ax.set_ylim(0, 12.5)
    ax.axis("off")

    fig.suptitle(
        "Cinnamoroll 5-DoF V1 — System Electrical, Power & Signal Wiring Architecture (Gate-02)",
        fontsize=13.5, fontweight="bold", y=0.97
    )

    # ---- Zone backgrounds ----
    ax.add_patch(FancyBboxPatch((0.4, 0.5), 7.2, 11.1, boxstyle="round,pad=0.2,rounding_size=0.4", fc="#fffbeb", ec="#f59e0b", ls="--", lw=1.2))
    ax.text(4.0, 11.3, "TORSO LOWER BAY (z=12..46 mm) — POWER & MCU", ha="center", fontsize=8.0, fontweight="bold", color="#b45309")

    ax.add_patch(FancyBboxPatch((8.2, 0.5), 7.2, 11.1, boxstyle="round,pad=0.2,rounding_size=0.4", fc="#eff6ff", ec="#3b82f6", ls="--", lw=1.2))
    ax.text(11.8, 11.3, "TORSO FIXED SENSORS & YAW PLATFORM (z=48..88 mm)", ha="center", fontsize=8.0, fontweight="bold", color="#1d4ed8")

    ax.add_patch(FancyBboxPatch((16.2, 0.5), 7.4, 11.1, boxstyle="round,pad=0.2,rounding_size=0.4", fc="#fdf2f8", ec="#ec4899", ls="--", lw=1.2))
    ax.text(19.9, 11.3, "HEAD (z=118..200 mm) — VIA Ø10 HOLLOW SHAFT", ha="center", fontsize=8.0, fontweight="bold", color="#be185d")

    # ---- Power Zone ----
    box(ax, 1.0, 8.9, 6.0, 1.7, "USB-C PD / 2S 7.4V LiPo (2000mAh)", "BMS Protection + Power-Path Switch\nStall upper bound ref: 5.6 A", fc="#fef3c7", ec="#d97706")
    box(ax, 1.0, 6.2, 6.0, 1.8, "6V / 8A Sync Buck + Current Limit", "Star bus R_path ≤ 0.12 Ω | 1000µF bulk cap\n2.2A peak -> 5.74 V (ΔV = 0.26 V OK)", fc="#fee2e2", ec="#dc2626", tc="#991b1b")
    box(ax, 1.0, 3.8, 2.7, 1.5, "5V / 3.3V LDO", "Clean logic & audio rail\nIsolated from servo noise", fc="#e0f2fe", ec="#0284c7")
    box(ax, 4.1, 3.8, 2.9, 1.5, "ESP32-S3-N16R8", "100 Hz IK & safety loop\nDual UART (STS / SCS iso.)", fc="#dcfce7", ec="#16a34a", tc="#166534")
    box(ax, 1.0, 1.2, 6.0, 1.6, "Host PC Brain (RTX 3060 / Cloud)", "Vision, Memory, Emotion FSM, MuJoCo/Rerun\nWi-Fi / USB-C low-latency link", fc="#ede9fe", ec="#7c3aed", tc="#5b21b6")

    # ---- Middle Zone: Fixed Torso Sensors + STS Bus ----
    box(ax, 8.8, 8.6, 6.0, 2.0, "STS Servo Bus (UART1, LITTLE-ENDIAN)", "3× ST-3032-C001 (12-bit MagEnc, 32×12×27.5mm)\nID1: Yaw (m0.8 24T/36T) | ID2/3: Tilt L/R (2-RUS)", fc="#dbeafe", ec="#2563eb", tc="#1e3a8a")
    box(ax, 8.8, 5.7, 6.0, 1.8, "Fixed Torso 3-Mic Array (I2S Sync)", "3× INMP441 (Shared BCLK/WS, soft silicone mount)\nL(0,+42,72) | R(0,-42,72) | F(48,0,58) mm", fc="#dcfce7", ec="#15803d")
    box(ax, 8.8, 3.4, 6.0, 1.5, "MAX98357A + Ø28mm 3W Speaker", "I2S DAC/Amp (echo-gated against 3-mic)\nOptional Mute-First disable switch", fc="#f1f5f9", ec="#475569")
    box(ax, 8.8, 1.2, 2.8, 1.5, "Back FSR Pad", "ADC + pull-down\n(-48, 0, 62) mm", fc="#ffedd5", ec="#ea580c")
    box(ax, 12.0, 1.2, 2.8, 1.5, "ICM-42688-P IMU", "I2C | Tilt/pickup/tip\ndetection (in torso)", fc="#e0e7ff", ec="#4338ca")

    # ---- Right Zone: Head (through Ø10 conduit) ----
    box(ax, 16.8, 8.6, 6.2, 2.0, "SCS Servo Bus (UART2, BIG-ENDIAN)", "2× SCS0009 (Potentiometer, rated 0.0735 N·m)\nID1: Ear L | ID2: Ear R (≤0.049 N·m, ≤2.8 rad/s)", fc="#fce7f3", ec="#db2777", tc="#9d174d")
    box(ax, 16.8, 5.8, 6.2, 1.8, "Right-Eye Micro Camera (Ø8 mm)", "Hidden behind glossy blue acrylic eye (+15° tilt)\nDVP/FPC or flexible USB | Black optical baffle", fc="#e0f2fe", ec="#0284c7", tc="#0c4a6e")
    box(ax, 16.8, 3.2, 6.2, 1.7, "Head-Top Multi-Zone Touch (MPR121)", "I2C + conductive fabric zones\nBaseline frozen during contact -> interrupt gaze", fc="#ffedd5", ec="#ea580c", tc="#9a3412")
    box(ax, 16.8, 1.1, 6.2, 1.4, "Ø10 mm Hollow Conduit & Rear Window", "30AWG ultra-flex silicone wires + service loop\nExits BELOW solid U-joint cross block (-X)", fc="#f1f5f9", ec="#64748b")

    # ---- Arrows ----
    arrow(ax, 4.0, 8.9, 4.0, 8.0, "7.4V", "#d97706", 2.4)
    arrow(ax, 2.3, 6.2, 2.3, 5.3, "6V", "#dc2626", 1.8)
    arrow(ax, 3.7, 4.55, 4.1, 4.55, "3.3V", "#0284c7", 1.6)
    arrow(ax, 5.5, 3.8, 5.5, 2.8, "Wi-Fi / USB", "#7c3aed", 1.6)
    arrow(ax, 7.0, 7.3, 8.8, 9.4, "6V High-Current Star", "#dc2626", 2.6)
    arrow(ax, 7.0, 7.0, 16.8, 9.4, "6V Servo (via Ø10)", "#dc2626", 2.0, ls="--", rad=-0.08)

    arrow(ax, 7.0, 4.8, 8.8, 9.0, "UART1 TTL 1M", "#2563eb", 1.6)
    arrow(ax, 7.0, 4.6, 8.8, 6.5, "I2S Sync", "#15803d", 1.5)
    arrow(ax, 7.0, 4.3, 8.8, 4.1, "I2S", "#475569", 1.4)
    arrow(ax, 6.5, 3.8, 10.2, 2.7, "ADC", "#ea580c", 1.3)
    arrow(ax, 6.8, 3.8, 13.4, 2.7, "I2C", "#4338ca", 1.3)

    arrow(ax, 14.8, 9.2, 16.8, 9.2, "UART2 (iso.)", "#db2777", 1.5, ls="--")
    arrow(ax, 14.8, 6.7, 16.8, 6.7, "Cam FPC/USB", "#0284c7", 1.6)
    arrow(ax, 14.8, 4.0, 16.8, 4.0, "I2C + 3.3V", "#ea580c", 1.4)

    # Legend note
    ax.text(12.0, 0.12, "CRITICAL: Never mix STS (little-endian) and SCS (big-endian) on the same un-isolated bus during initial ID setup (ADR-002 / GATE-02).",
            ha="center", fontsize=7.5, fontweight="bold", color="#991b1b")

    out_p = Path(__file__).resolve().parent / "cinnamoroll_wiring_diagram.png"
    plt.tight_layout(rect=[0, 0.02, 1, 0.94])
    fig.savefig(out_p)
    plt.close(fig)
    print("WIRING_DIAGRAM_OK:", out_p)


if __name__ == "__main__":
    main()
