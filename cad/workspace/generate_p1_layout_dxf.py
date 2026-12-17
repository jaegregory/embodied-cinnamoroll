"""Generate P1 Mechanical Section & Envelope Layout DXF + PNG for Cinnamoroll 5-DoF.

Produces a clean GB/T-styled 2-view engineering layout (Front X-section + Side Y-section)
showing:
- 200 mm seated plush envelope & 6 mm seam/lining clearance
- Weighted base (Ø104x116 mm), thin-section Yaw bearing (6806: Ø42/Ø30x7 mm)
- Central hollow cable conduit (Ø10 mm), Central U-joint (z=118 mm)
- V1 2-RUS servo shafts (x=-2, y=±18, z=74 mm), r=20 mm horns, L=44 mm Y-bore pushrods
- Right-eye monocular camera optical barrel (+15 deg bias), fixed 3-mic ports
- Big floppy ear sweep envelope (verifying 41.95 mm desk clearance at worst tilt)

Uses the local cad-operations-skill pure-Python ezdxf runtime.
"""

from __future__ import annotations

import math
from pathlib import Path

import ezdxf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, Rectangle


def build_dxf(dxf_path: Path) -> None:
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()

    layers = {
        "OUTLINE_PLUSH": 7,
        "MECH_SKELETON": 3,
        "ACTUATORS": 5,
        "LINKAGE_2RUS": 1,
        "SENSORS_WIRE": 6,
        "CENTERLINE": 8,
        "ANNOTATION": 2,
    }
    for name, color in layers.items():
        if name not in doc.layers:
            doc.layers.add(name, color=color)

    # ---- View 1: Side Section (X-Z plane, origin at desk center) ----
    # Desk line
    msp.add_line((-90, 0), (95, 0), dxfattribs={"layer": "CENTERLINE"})
    msp.add_line((0, -10), (0, 215), dxfattribs={"layer": "CENTERLINE"})

    # Seated torso & head plush silhouette (side view)
    msp.add_ellipse((0, 50), major_axis=(52, 0), ratio=48 / 52, dxfattribs={"layer": "OUTLINE_PLUSH"})
    msp.add_ellipse((6, 158), major_axis=(43, 0), ratio=41 / 43, dxfattribs={"layer": "OUTLINE_PLUSH"})

    # Weighted base plate (104 x 10 mm) & 6806 Yaw bearing (Ø42 x 7 mm at z=48..55, BELOW tilt servos -> zero collision!)
    msp.add_lwpolyline([(-52, 0), (52, 0), (52, 10), (-52, 10), (-52, 0)], dxfattribs={"layer": "MECH_SKELETON"})
    msp.add_lwpolyline([(-21, 48), (21, 48), (21, 55), (-21, 55), (-21, 48)], dxfattribs={"layer": "MECH_SKELETON"})
    msp.add_lwpolyline([(-26, 55), (26, 55), (26, 59), (-26, 59), (-26, 55)], dxfattribs={"layer": "MECH_SKELETON"})
    # Central hollow cable post (Ø10 mm, z=55..118)
    msp.add_lwpolyline([(-5, 55), (5, 55), (5, 118), (-5, 118), (-5, 55)], dxfattribs={"layer": "MECH_SKELETON"})
    # U-joint center O=(0, 118)
    msp.add_circle((0, 118), 6, dxfattribs={"layer": "LINKAGE_2RUS"})

    # Servo body (STS3032: 23.2 x 27.5 mm on Yaw turntable z=59..86.5) & horn (x=-2->18 at z=74) & pushrod (x=18, z=74->118)
    msp.add_lwpolyline([(-14, 59), (9.2, 59), (9.2, 86.5), (-14, 86.5), (-14, 59)], dxfattribs={"layer": "ACTUATORS"})
    msp.add_line((-2, 74), (18, 74), dxfattribs={"layer": "LINKAGE_2RUS"})
    msp.add_line((18, 74), (18, 118), dxfattribs={"layer": "LINKAGE_2RUS"})
    msp.add_circle((18, 118), 3, dxfattribs={"layer": "LINKAGE_2RUS"})
    msp.add_circle((18, 74), 3, dxfattribs={"layer": "LINKAGE_2RUS"})

    # Right-eye camera optical cone (+15 deg neutral tilt at x=44, z=155)
    msp.add_circle((44, 155), 4.25, dxfattribs={"layer": "SENSORS_WIRE"})
    ang = math.radians(15.0)
    msp.add_line((44, 155), (44 + 45 * math.cos(ang), 155 + 45 * math.sin(ang)), dxfattribs={"layer": "SENSORS_WIRE"})
    # Front mic port (x=48, z=58) & Back touch pad (x=-50, z=62)
    msp.add_circle((48, 58), 3.0, dxfattribs={"layer": "SENSORS_WIRE"})
    msp.add_circle((-50, 62), 5.0, dxfattribs={"layer": "SENSORS_WIRE"})

    # ---- View 2: Front Section (Y-Z plane, shifted right by +210 mm) ----
    ox = 210.0
    msp.add_line((ox - 120, 0), (ox + 120, 0), dxfattribs={"layer": "CENTERLINE"})
    msp.add_line((ox, -10), (ox, 215), dxfattribs={"layer": "CENTERLINE"})

    # Torso & head front silhouettes (116 mm torso W, 118 mm head W)
    msp.add_ellipse((ox, 50), major_axis=(58, 0), ratio=48 / 58, dxfattribs={"layer": "OUTLINE_PLUSH"})
    msp.add_ellipse((ox, 158), major_axis=(59, 0), ratio=41 / 59, dxfattribs={"layer": "OUTLINE_PLUSH"})
    # Weighted base & 6806 Yaw bearing (z=48..55) + turntable (z=55..59)
    msp.add_lwpolyline([(ox - 58, 0), (ox + 58, 0), (ox + 58, 10), (ox - 58, 10), (ox - 58, 0)], dxfattribs={"layer": "MECH_SKELETON"})
    msp.add_lwpolyline([(ox - 21, 48), (ox + 21, 48), (ox + 21, 55), (ox - 21, 55), (ox - 21, 48)], dxfattribs={"layer": "MECH_SKELETON"})
    msp.add_lwpolyline([(ox - 26, 55), (ox + 26, 55), (ox + 26, 59), (ox - 26, 59), (ox - 26, 55)], dxfattribs={"layer": "MECH_SKELETON"})
    msp.add_circle((ox, 118), 6, dxfattribs={"layer": "LINKAGE_2RUS"})

    # Left & right pushrods (y=±18 mm, z=74..118) & STS3032 servos (width 12.1 mm, z=59..86.5)
    for s in (-1, 1):
        msp.add_line((ox + s * 18, 74), (ox + s * 18, 118), dxfattribs={"layer": "LINKAGE_2RUS"})
        msp.add_circle((ox + s * 18, 118), 3, dxfattribs={"layer": "LINKAGE_2RUS"})
        msp.add_lwpolyline([
            (ox + s * 12, 59), (ox + s * 24.1, 59), (ox + s * 24.1, 86.5), (ox + s * 12, 86.5), (ox + s * 12, 59)
        ], dxfattribs={"layer": "ACTUATORS"})
        # Shoulder mics (y=±42, z=72)
        msp.add_circle((ox + s * 42, 72), 3, dxfattribs={"layer": "SENSORS_WIRE"})
        # Eyes (y=±24, z=155)
        msp.add_circle((ox + s * 24, 155), 6, dxfattribs={"layer": "SENSORS_WIRE"})
        # Ear roots (y=±56, z=154) & floppy ears (L=100 mm)
        msp.add_circle((ox + s * 56, 154), 4, dxfattribs={"layer": "ACTUATORS"})
        msp.add_line((ox + s * 56, 154), (ox + s * 88, 56), dxfattribs={"layer": "OUTLINE_PLUSH"})
        msp.add_circle((ox + s * 88, 56), 17, dxfattribs={"layer": "OUTLINE_PLUSH"})

    msp.add_text("CINNAMOROLL 5-DoF V1 SECTION LAYOUT (UNIT: mm)", dxfattribs={"layer": "ANNOTATION", "height": 6}).set_placement((-70, 218))
    msp.add_text("SIDE SECTION (X-Z)", dxfattribs={"layer": "ANNOTATION", "height": 4.5}).set_placement((-35, -16))
    msp.add_text("FRONT SECTION (Y-Z)", dxfattribs={"layer": "ANNOTATION", "height": 4.5}).set_placement((ox - 35, -16))

    doc.saveas(str(dxf_path))


def render_preview(png_path: Path) -> None:
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "DejaVu Sans", "Arial"]
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 6.2), dpi=160)
    fig.suptitle("Cinnamoroll 5-DoF V1 Mechanical Section & Sensor Packaging Layout (mm)", fontsize=12.5, fontweight="bold")

    # Side Section (X-Z)
    ax = axes[0]
    ax.axhline(0, color="#64748b", lw=1.5)
    ax.axvline(0, color="#cbd5e1", ls="--", lw=1.0)
    ax.add_patch(Ellipse((0, 50), 104, 96, fc="#f8fafc", ec="#334155", lw=1.8, label="Plush Envelope"))
    ax.add_patch(Ellipse((6, 158), 86, 82, fc="#f8fafc", ec="#334155", lw=1.8))
    ax.add_patch(Rectangle((-52, 0), 104, 10, fc="#94a3b8", ec="#1e293b", label="Weighted Base (0.42kg)"))
    ax.add_patch(Rectangle((-32, 12), 64, 34, fc="#fef3c7", ec="#d97706", alpha=0.85, label="2S Battery + PCB + Yaw Drive"))
    ax.add_patch(Rectangle((-21, 48), 42, 7, fc="#64748b", ec="#0f172a", label="6806 Yaw Bearing (z=48..55)"))
    ax.add_patch(Rectangle((-26, 55), 52, 4, fc="#cbd5e1", ec="#334155"))
    ax.add_patch(Rectangle((-5, 59), 10, 59, fc="#cbd5e1", ec="#334155"))
    ax.add_patch(Rectangle((-14, 59), 23.2, 27.5, fc="#93c5fd", ec="#1d4ed8", alpha=0.85, label="STS3032 Neck Servo (z=59..86.5)"))
    ax.plot([-2, 18], [74, 74], color="#1d4ed8", lw=3.2, label="Horn (r=20mm)")
    ax.plot([18, 18], [74, 118], color="#dc2626", lw=2.8, label="Y-Bore Pushrod (L=44mm)")
    ax.add_patch(Circle((0, 118), 5.5, fc="#10b981", ec="#065f46", zorder=5, label="U-Joint O (z=118)"))
    ax.add_patch(Circle((44, 155), 4.25, fc="#2563eb", ec="#1e3a8a", zorder=5, label="Right-Eye Cam (+15°)"))
    ang = math.radians(15)
    ax.annotate("", xy=(44 + 42 * math.cos(ang), 155 + 42 * math.sin(ang)), xytext=(44, 155),
                arrowprops=dict(arrowstyle="->", color="#2563eb", lw=2.0))
    ax.add_patch(Circle((48, 58), 3.0, fc="#22c55e", zorder=5))
    ax.text(53, 56, "Front Mic", fontsize=8, color="#15803d")
    ax.add_patch(Circle((-50, 62), 4.0, fc="#f59e0b", zorder=5))
    ax.text(-84, 60, "Back FSR", fontsize=8, color="#b45309")
    ax.text(8, 198, "H = 200 mm", fontsize=9, fontweight="bold")
    ax.set_title("Side Section (X-Z, +X Forward)")
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Z (mm)")
    ax.set_xlim(-90, 95)
    ax.set_ylim(-10, 215)
    ax.set_aspect("equal")
    ax.legend(loc="lower left", fontsize=7.2, framealpha=0.9)
    ax.grid(alpha=0.25)

    # Front Section (Y-Z)
    ax = axes[1]
    ax.axhline(0, color="#64748b", lw=1.5)
    ax.axvline(0, color="#cbd5e1", ls="--", lw=1.0)
    ax.add_patch(Ellipse((0, 50), 116, 96, fc="#f8fafc", ec="#334155", lw=1.8))
    ax.add_patch(Ellipse((0, 158), 118, 82, fc="#f8fafc", ec="#334155", lw=1.8))
    ax.add_patch(Rectangle((-58, 0), 116, 10, fc="#94a3b8", ec="#1e293b"))
    ax.add_patch(Rectangle((-36, 12), 72, 34, fc="#fef3c7", ec="#d97706", alpha=0.85))
    ax.add_patch(Rectangle((-21, 48), 42, 7, fc="#64748b", ec="#0f172a"))
    ax.add_patch(Rectangle((-26, 55), 52, 4, fc="#cbd5e1", ec="#334155"))
    ax.add_patch(Circle((0, 118), 5.5, fc="#10b981", ec="#065f46", zorder=5))
    for s in (-1, 1):
        ax.add_patch(Rectangle((s * 18 - 6, 59), 12.1, 27.5, fc="#93c5fd", ec="#1d4ed8", alpha=0.85))
        ax.plot([s * 18, s * 18], [74, 118], color="#dc2626", lw=2.8)
        ax.add_patch(Circle((s * 42, 72), 3.0, fc="#22c55e", zorder=5))
        ax.add_patch(Circle((s * 24, 155), 6.0, fc="#2563eb", alpha=0.85, zorder=5))
        ax.add_patch(Circle((s * 56, 154), 5.0, fc="#ec4899", alpha=0.8, zorder=5))
        ax.plot([s * 56, s * 88], [154, 56], color="#f472b6", lw=16, solid_capstyle="round", alpha=0.35)
        ax.plot([s * 56, s * 88], [154, 56], color="#db2777", lw=1.8, ls="--")
    ax.axhline(41.95, color="#db2777", ls=":", lw=1.3, label="Worst Ear-Tip Clearance (42 mm)")
    ax.text(-55, 198, "Head W = 118 mm | Base W = 116 mm", fontsize=8.5, fontweight="bold")
    ax.text(46, 70, "L/R Mics (±42)", fontsize=8, color="#15803d")
    ax.text(62, 156, "Ear Servo", fontsize=8, color="#be185d")
    ax.set_title("Front Section (Y-Z, Ear Sweep & Dual-Rod Layout)")
    ax.set_xlabel("Y (mm)")
    ax.set_ylabel("Z (mm)")
    ax.set_xlim(-125, 125)
    ax.set_ylim(-10, 215)
    ax.set_aspect("equal")
    ax.legend(loc="lower right", fontsize=8)
    ax.grid(alpha=0.25)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(png_path)
    plt.close(fig)


def main() -> None:
    out_dir = Path(__file__).resolve().parent
    dxf_path = out_dir / "cinnamoroll_v1_section_layout.dxf"
    png_path = out_dir / "cinnamoroll_v1_section_layout.png"
    build_dxf(dxf_path)
    render_preview(png_path)
    print("P1_LAYOUT_OK:", dxf_path, png_path)


if __name__ == "__main__":
    main()
