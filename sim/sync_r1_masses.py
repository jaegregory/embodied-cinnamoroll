"""Reconcile real OpenCascade.js R1 STEP part volumes against MuJoCo MJCF head/neck mass budget.

Reads `cad/workspace/gate02_core/step/manifest.json` and computes estimated masses using
realistic material densities:
- PA12 Nylon (3D printed structural skeleton): 1.02 g/cm³
- POM Delrin (m0.8 gears): 1.41 g/cm³
- Stainless Steel / Brass (cross block, rods): 7.85 g/cm³
- Aluminum 6061 (optional horns/rods): 2.70 g/cm³
"""

from __future__ import annotations

import json
from pathlib import Path

DENSITY_G_CM3 = {
    "01_yaw_seat.step": ("PA12", 1.02),
    "02_outer_keeper.step": ("PA12", 1.02),
    "04_hollow_table.step": ("PA12", 1.02),
    "05_inner_spacer.step": ("Alu/PA12", 1.02),
    "06_yaw_36T.step": ("POM", 1.41),
    "07_yaw_24T.step": ("POM", 1.41),
    "08_lower_yoke.step": ("PA12", 1.02),
    "09_cross.step": ("Steel (rec.)", 7.85),
    "10_upper_yoke.step": ("PA12", 1.02),
    "11_rod_L.step": ("Alu/Steel", 2.70),
    "11_rod_R.step": ("Alu/Steel", 2.70),
    "12_horn_L.step": ("Alu", 2.70),
    "12_horn_R.step": ("Alu", 2.70),
    "13_skull_front.step": ("PA12", 1.02),
    "14_skull_rear.step": ("PA12", 1.02),
    "15_ear_L.step": ("PA12", 1.02),
    "15_ear_R.step": ("PA12", 1.02),
}

HEAD_MOVING_PARTS = {"10_upper_yoke.step", "13_skull_front.step", "14_skull_rear.step", "15_ear_L.step", "15_ear_R.step"}
YAW_MOVING_PARTS = {"04_hollow_table.step", "05_inner_spacer.step", "06_yaw_36T.step", "08_lower_yoke.step", "09_cross.step", "11_rod_L.step", "11_rod_R.step", "12_horn_L.step", "12_horn_R.step"}


def main() -> None:
    repo = Path(__file__).resolve().parents[1]
    manifest_p = repo / "cad" / "workspace" / "gate02_core" / "step" / "manifest.json"
    data = json.loads(manifest_p.read_text(encoding="utf-8"))

    rows = []
    head_cad_g = 0.0
    yaw_cad_g = 0.0
    static_cad_g = 0.0

    for rec in data["records"]:
        fn = rec["file"]
        if "_REF" in fn or fn.startswith("00_"):
            continue
        vol_cm3 = rec["volume_mm3"] / 1000.0
        mat, rho = DENSITY_G_CM3.get(fn, ("PA12", 1.02))
        mass_g = vol_cm3 * rho
        if fn in HEAD_MOVING_PARTS:
            head_cad_g += mass_g
            group = "head_tilt"
        elif fn in YAW_MOVING_PARTS:
            yaw_cad_g += mass_g
            group = "yaw_platform"
        else:
            static_cad_g += mass_g
            group = "stationary"
        rows.append({"file": fn, "group": group, "material": mat, "vol_cm3": round(vol_cm3, 2), "mass_g": round(mass_g, 2)})

    # Add non-CAD head components (from Gate-02 Q1)
    head_extras_g = {
        "2x_SCS0009_servos": 26.4,
        "2x_ears_TPU_and_plush_target": 50.0,
        "camera_and_eye_acrylics_est": 12.0,
        "head_plush_skin_and_lining_est": 45.0,
        "harness_fasteners_touch_est": 18.0,
    }
    head_total_g = head_cad_g + sum(head_extras_g.values())

    report = {
        "r1_cad_part_masses": rows,
        "subtotals_g": {
            "stationary_cad_g": round(static_cad_g, 1),
            "yaw_platform_cad_g": round(yaw_cad_g, 1),
            "yaw_plus_2x_STS3032_g": round(yaw_cad_g + 41.2, 1),
            "head_cad_g": round(head_cad_g, 1),
            "head_extras_g": head_extras_g,
            "head_estimated_total_g": round(head_total_g, 1),
        },
        "mjcf_comparison_g": {
            "mjcf_nominal_head_plus_ears_g": 240.0,
            "mjcf_worst_head_plus_ears_g": 300.0,
            "delta_vs_nominal_g": round(head_total_g - 240.0, 1),
            "within_worst_case_300g_envelope": head_total_g <= 300.0,
            "mjcf_yaw_platform_g": 60.0,
            "yaw_plus_servos_delta_g": round((yaw_cad_g + 41.2) - 60.0, 1),
        },
    }

    out_p = repo / "sim" / "outputs" / "r1_mass_reconciliation.json"
    out_p.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report["subtotals_g"], indent=2, ensure_ascii=False))
    print(json.dumps(report["mjcf_comparison_g"], indent=2, ensure_ascii=False))
    print("SAVED:", out_p)


if __name__ == "__main__":
    main()
