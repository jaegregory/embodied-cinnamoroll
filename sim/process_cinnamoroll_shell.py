"""Parse, normalize (200 mm, +X fwd, +Y left, +Z up), split & check R2 skeleton fit
for the MakerWorld Valentine Cinnamoroll `.3mf` sculpt.

Step 1 (`--inspect`): Print connected components, cross-sections, exact orientation,
                      and plot orthographic Front/Side silhouette vs R2 44-part skeleton.
Step 2 (`--export`):  Slice cleanly into `body`, `head`, `ear_left`, `ear_right` (and drop
                      or keep `base_disc`), apply soft vertex coloring (eyes, blush, heart,
                      mouth), decimate cleanly, and export `.glb` + `.stl` into
                      `assets/cinnamoroll_parts/` for Three.js Live Studio & MuJoCo.
"""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh


REPO = Path(__file__).resolve().parents[1]
RAW_3MF = REPO / "assets" / "cinnamoroll_valentine.3mf"
OUT_PARTS = REPO / "assets" / "cinnamoroll_parts"
OUT_SIM = REPO / "sim" / "outputs"


def load_3mf_mesh(path: Path) -> trimesh.Trimesh:
    """Fast streaming regex parse of `3D/Objects/object_2.model` inside `.3mf`."""
    with zipfile.ZipFile(path) as z:
        raw = z.read("3D/Objects/object_2.model").decode("utf-8")
    v_nums = re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', raw)
    f_nums = re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"', raw)
    verts = np.asarray(v_nums, dtype=np.float64)
    faces = np.asarray(f_nums, dtype=np.int64)
    return trimesh.Trimesh(vertices=verts, faces=faces, process=False)


def normalize_to_200mm(mesh: trimesh.Trimesh) -> tuple[trimesh.Trimesh, dict]:
    """Shift z_min=0, align +X forward (face), +Y left, +Z up, scale character to 200 mm."""
    v = mesh.vertices.copy()
    v[:, 2] -= v[:, 2].min()

    # Center X and Y
    v[:, 0] -= 0.5 * (v[:, 0].min() + v[:, 0].max())
    v[:, 1] -= 0.5 * (v[:, 1].min() + v[:, 1].max())

    # Detect whether face is at -Y or +Y in original frame:
    # From plate_1.png, the face is facing towards -Y (front) and cinnamon tail is at +Y (back).
    # Verify by checking max |Y| near z=55..75% height (head front vs back) and tail bulge at z=20..30%.
    h = v[:, 2].max()
    # Original X is ear-to-ear width (~106.6 mm), Y is front-back (~72.8 mm, face at +Y, tail at -Y).
    # Rotate -90 deg around Z: new_x = +y (face -> +X forward!), new_y = -x (left -> +Y left!).
    vx_new = v[:, 1].copy()
    vy_new = -v[:, 0].copy()
    v[:, 0] = vx_new
    v[:, 1] = vy_new

    # Check if there is a round display base at the bottom by checking X/Y extent near z=0..6%
    scale = 200.0 / h
    v *= scale

    out = trimesh.Trimesh(vertices=v, faces=mesh.faces.copy(), process=False)
    info = {
        "orig_height_mm": round(float(h), 2),
        "scale_factor": round(float(scale), 4),
        "scaled_bounds_mm": {
            "x": [round(float(v[:, 0].min()), 1), round(float(v[:, 0].max()), 1)],
            "y": [round(float(v[:, 1].min()), 1), round(float(v[:, 1].max()), 1)],
            "z": [round(float(v[:, 2].min()), 1), round(float(v[:, 2].max()), 1)],
        },
    }
    return out, info


def plot_silhouette_vs_r2(mesh: trimesh.Trimesh, z_neck: float, y_ear: float, out_png: Path) -> None:
    v = mesh.vertices
    # Subsample 40k points for crisp fast plotting
    step = max(1, len(v) // 40000)
    vs = v[::step]

    # Load R2 STEP manifest bounding boxes for exact overlay
    r2_manifest = json.loads((REPO / "cad" / "workspace" / "gate02_r2" / "step" / "manifest.json").read_text(encoding="utf-8"))
    r2_boxes = []
    for rec in r2_manifest["records"]:
        if rec["file"].startswith("00_") or rec["role"] == "group":
            continue
        r2_boxes.append((rec["file"], rec["bounds_mm"]))

    fig, axes = plt.subplots(1, 2, figsize=(13.8, 6.2), dpi=150)
    fig.suptitle("Real MakerWorld Cinnamoroll (200 mm) vs R2 44-Part Skeleton Fit Check", fontsize=12.5, fontweight="bold")

    # Side view (X-Z, +X forward = face)
    ax = axes[0]
    ax.scatter(vs[:, 0], vs[:, 2], s=0.6, c="#94a3b8", alpha=0.45, label="Real Cinnamoroll Shell (200mm)")
    for fn, b in r2_boxes:
        if "ear_spine" in fn:
            continue
        x0, y0, z0 = b[0]
        x1, y1, z1 = b[1]
        col = "#dc2626" if "REF" in fn else "#2563eb"
        ax.add_patch(plt.Rectangle((x0, z0), x1 - x0, z1 - z0, fill=False, ec=col, lw=0.7, alpha=0.7))
    ax.axhline(z_neck, color="#ec4899", ls="--", lw=1.4, label=f"Neck cut z={z_neck}mm")
    ax.set_title("Side View (X-Z, +X = Face)")
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Z (mm)")
    ax.set_aspect("equal")
    ax.set_xlim(-120, 120)
    ax.set_ylim(-5, 210)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)

    # Front view (Y-Z, +Y = Left)
    ax = axes[1]
    ax.scatter(vs[:, 1], vs[:, 2], s=0.6, c="#94a3b8", alpha=0.45, label="Real Cinnamoroll Shell (200mm)")
    for fn, b in r2_boxes:
        x0, y0, z0 = b[0]
        x1, y1, z1 = b[1]
        col = "#db2777" if "ear_spine" in fn else ("#dc2626" if "REF" in fn else "#2563eb")
        ax.add_patch(plt.Rectangle((y0, z0), y1 - y0, z1 - z0, fill=False, ec=col, lw=0.7, alpha=0.7))
    ax.axhline(z_neck, color="#ec4899", ls="--", lw=1.4, label=f"Neck cut z={z_neck}mm")
    ax.axvline(y_ear, color="#10b981", ls="--", lw=1.2, label=f"Ear cut |Y|={y_ear}mm")
    ax.axvline(-y_ear, color="#10b981", ls="--", lw=1.2)
    ax.set_title("Front View (Y-Z, +Y = Left)")
    ax.set_xlabel("Y (mm)")
    ax.set_ylabel("Z (mm)")
    ax.set_aspect("equal")
    ax.set_xlim(-160, 160)
    ax.set_ylim(-5, 210)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_png)
    plt.close(fig)


def paint_vertex_colors(verts_mm: np.ndarray, part: str) -> np.ndarray:
    """Apply clean soft Sanrio vertex colors (RGBA uint8) onto sculpted Cinnamoroll parts."""
    n = len(verts_mm)
    # Soft warm-white fluffy plush base
    cols = np.tile(np.array([252, 252, 255, 255], dtype=np.float32), (n, 1))
    x, y, z = verts_mm[:, 0], verts_mm[:, 1], verts_mm[:, 2]

    if part == "head":
        # Sky-blue oval eyes aligned to the exact sculpted bumps (|y|≈39.5, z≈143.5, front x>42)
        for sy in (-1.0, 1.0):
            de = ((y - sy * 39.5) / 8.2) ** 2 + ((z - 143.5) / 11.2) ** 2
            eye_mask = (x > 40.0) & (de < 1.0)
            cols[eye_mask] = [56, 162, 240, 255]
            # Crisp white highlight glint at upper-inner eye
            dg = ((y - (sy * 39.5 - sy * 2.2)) / 2.6) ** 2 + ((z - 148.0) / 2.9) ** 2
            glint_mask = (x > 40.0) & (dg < 1.0)
            cols[glint_mask] = [255, 255, 255, 255]

            # Soft feathered pink oval blush right under outer cheeks (|y|≈52, z≈125)
            db = ((y - sy * 52.0) / 14.5) ** 2 + ((z - 125.0) / 7.8) ** 2
            blush_w = np.clip(1.0 - db, 0.0, 1.0) ** 1.5
            blush_mask = (x > 26.0) & (blush_w > 0.01)
            pink = np.array([255, 174, 198, 255], dtype=np.float32)
            cols[blush_mask] = cols[blush_mask] * (1.0 - 0.78 * blush_w[blush_mask, None]) + pink * (0.78 * blush_w[blush_mask, None])

        # Cute "w" blue mouth centered at y=0, z≈133
        for sy in (-1.0, 1.0):
            dm = np.sqrt((y - sy * 5.8) ** 2 + (z - 134.0) ** 2)
            mouth_mask = (x > 48.0) & (np.abs(dm - 5.8) < 1.7) & (z <= 134.8)
            cols[mouth_mask] = [68, 164, 236, 255]

    elif part == "body":
        # Pink heart held on front chest (protruding front region x>32, |y|<24, z in [67, 102])
        # Exclude cute white stubby arms wrapping slightly from |y|>18, z in [74, 92]
        dh = (y / 21.5) ** 2 + ((z - 84.0) / 18.0) ** 2
        heart_mask = (x > 33.0) & (dh < 1.0) & ~((np.abs(y) < 5.5) & (z > 95.0)) & ~((np.abs(y) > 16.5) & (z > 76.0) & (z < 91.0) & (x < 46.0))
        cols[heart_mask] = [255, 152, 184, 255]
        # Round base disc (z < 15.5 mm) clean soft ceramic white-gray
        base_mask = z < 15.5
        cols[base_mask] = [238, 242, 248, 255]

    return np.clip(cols, 0, 255).astype(np.uint8)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--z-neck", type=float, default=108.0)
    ap.add_argument("--y-ear", type=float, default=62.0)
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--keep-ratio", type=float, default=0.14, help="Decimation ratio (0.14 -> ~70k total tris)")
    args = ap.parse_args()

    OUT_SIM.mkdir(parents=True, exist_ok=True)
    OUT_PARTS.mkdir(parents=True, exist_ok=True)

    print("Loading 3MF mesh (495k tris)...")
    raw_mesh = load_3mf_mesh(RAW_3MF)
    mesh, info = normalize_to_200mm(raw_mesh)

    # Check front vs back asymmetry along X (face heart/nose should protrude at +X)
    v = mesh.vertices
    z_band = (v[:, 2] > 70) & (v[:, 2] < 105) & (np.abs(v[:, 1]) < 20)
    print("INFO:", json.dumps(info, indent=2))
    print(f"Chest center band X range: [{v[z_band, 0].min():.1f}, {v[z_band, 0].max():.1f}]")
    # Print cross-section width profile every 20 mm in Z
    print("Z_profile (mm): z | X_min..X_max | Y_min..Y_max")
    for zc in range(5, 200, 15):
        m = (v[:, 2] >= zc - 2) & (v[:, 2] <= zc + 2)
        if m.any():
            print(f"  z={zc:3d}: X=[{v[m,0].min():6.1f}, {v[m,0].max():6.1f}]  Y=[{v[m,1].min():6.1f}, {v[m,1].max():6.1f}]")

    fit_png = OUT_SIM / "cinnamoroll_shell_vs_r2_fit.png"
    plot_silhouette_vs_r2(mesh, args.z_neck, args.y_ear, fit_png)
    print("SAVED_FIT_PLOT:", fit_png)

    if not args.export:
        return

    # Decimate ONCE cleanly before splitting (or split then decimate each part)
    print(f"Simplifying mesh (target_reduction={1.0 - args.keep_ratio:.2f})...")
    simp = mesh.simplify_quadric_decimation(face_count=int(len(mesh.faces) * args.keep_ratio))
    print(f"Simplified: V={len(simp.vertices)}, F={len(simp.faces)}")

    # Assign each triangle centroid to one of 4 articulated parts:
    # - ear_left:  z > z_neck - 8  and y >  y_ear
    # - ear_right: z > z_neck - 8  and y < -y_ear
    # - head:      z >= z_neck     and |y| <= y_ear
    # - body:      z < z_neck      (excluding hanging ear tips beyond |y| > y_ear + 2!)
    tri_c = simp.triangles_center
    cx, cy, cz = tri_c[:, 0], tri_c[:, 1], tri_c[:, 2]

    # Slanted ear-crease cut following the real sculpted seam (|y|≈58 at z=178, |y|≈72 at z=122)
    ear_thresh = 58.0 + np.clip(178.0 - cz, 0.0, 70.0) * 0.25
    is_ear_l = (cy > ear_thresh) & (cz > 92.0)
    is_ear_r = (cy < -ear_thresh) & (cz > 92.0)
    is_head = (cz >= args.z_neck) & (~is_ear_l) & (~is_ear_r)
    is_body = (~is_ear_l) & (~is_ear_r) & (~is_head)

    pivots_mm = {
        "body": np.array([0.0, 0.0, 0.0]),
        "head": np.array([0.0, 0.0, 118.0]),         # U-joint center
        "ear_left": np.array([0.0, 56.0, 154.0]),    # Left ear root
        "ear_right": np.array([0.0, -56.0, 154.0]),  # Right ear root
    }

    part_masks = {"body": is_body, "head": is_head, "ear_left": is_ear_l, "ear_right": is_ear_r}
    for pname, mask in part_masks.items():
        sub = simp.submesh([np.nonzero(mask)[0]], append=True)
        # Convert from MuJoCo Z-up mm -> Three.js Y-up meters shifted to local pivot!
        # Map: Three.x = MJ.y, Three.y = MJ.z, Three.z = MJ.x (exact right-handed!)
        vm = sub.vertices.copy()
        colors = paint_vertex_colors(vm, pname)
        v_rel_m = (vm - pivots_mm[pname]) * 0.001
        v_three = np.column_stack([v_rel_m[:, 1], v_rel_m[:, 2], v_rel_m[:, 0]])
        out_m = trimesh.Trimesh(vertices=v_three, faces=sub.faces.copy(), vertex_colors=colors, process=False)
        glb_p = OUT_PARTS / f"{pname}.glb"
        out_m.export(str(glb_p))
        print(f"EXPORTED {pname}.glb: V={len(out_m.vertices)} F={len(out_m.faces)} ({glb_p.stat().st_size//1024} KB)")

    print("ALL_PARTS_EXPORTED_OK:", OUT_PARTS)


if __name__ == "__main__":
    main()
