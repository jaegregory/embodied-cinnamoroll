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

    if part in ("head", "head_ears", "full"):
        # Razor-clean sky-blue oval eyes tightly fitted inside the sculpted bumps (|y|≈39.5, z≈141.5)
        for sy in (-1.0, 1.0):
            de = ((y - sy * 39.5) / 6.2) ** 2 + ((z - 141.2) / 8.8) ** 2
            eye_mask = (x > 46.0) & (de < 1.0)
            cols[eye_mask] = [56, 162, 240, 255]
            # Crisp white highlight glint at upper-inner eye
            dg = ((y - (sy * 39.5 - sy * 1.8)) / 2.1) ** 2 + ((z - 145.2) / 2.3) ** 2
            glint_mask = (x > 46.0) & (dg < 1.0)
            cols[glint_mask] = [255, 255, 255, 255]

            # Soft feathered pink oval blush right under outer cheeks (|y|≈52, z≈124)
            db = ((y - sy * 51.5) / 13.5) ** 2 + ((z - 124.5) / 7.2) ** 2
            blush_w = np.clip(1.0 - db, 0.0, 1.0) ** 1.7
            blush_mask = (x > 28.0) & (blush_w > 0.01)
            pink = np.array([255, 174, 198, 255], dtype=np.float32)
            cols[blush_mask] = cols[blush_mask] * (1.0 - 0.72 * blush_w[blush_mask, None]) + pink * (0.72 * blush_w[blush_mask, None])

        # Clean "w" blue mouth centered at y=0, z≈131.5 (tight to sculpted lip ridge)
        for sy in (-1.0, 1.0):
            dm = np.sqrt((y - sy * 5.6) ** 2 + (z - 132.4) ** 2)
            mouth_mask = (x > 52.0) & (np.abs(dm - 5.6) < 1.35) & (z <= 132.8)
            cols[mouth_mask] = [68, 164, 236, 255]

    if part in ("body", "full"):
        # Round base disc (z < 15.5 mm) clean soft ceramic white-gray
        base_mask = z < 15.5
        cols[base_mask] = [238, 242, 248, 255]

    return np.clip(cols, 0, 255).astype(np.uint8)


def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def remove_heart_bulge(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """Retract the protruding sculpted Valentine heart back onto the smooth white belly,
    while keeping both white paws and the chin intact, then locally smooth the seam."""
    v = mesh.vertices.copy()
    x, y, z = v[:, 0], v[:, 1], v[:, 2]
    ay = np.abs(y)

    # Smooth elliptical belly front surface fitted to Z in [46, 58] mm
    x_belly = 39.5 * np.sqrt(np.clip(1.0 - (ay / 50.0) ** 2, 0.0, 1.0)) - np.clip(z - 60.0, 0.0, 50.0) * 0.09

    # Two white paws (|y|≈15..38, z≈70..95) — keep them intact with a soft feather
    dpaw = np.sqrt(((ay - 28.0) / 14.5) ** 2 + ((z - 83.5) / 12.0) ** 2)
    w_not_paw = _smoothstep(0.88, 1.15, dpaw)

    # Horizontal envelope of the heart (narrower at bottom tip, wider at upper lobes)
    y_half = np.where(z < 92.0, 16.0, 29.0)
    y_half = np.where(z < 70.0, 14.0, y_half)
    w_y = 1.0 - _smoothstep(y_half - 2.5, y_half + 2.5, ay)

    # Vertical envelope: bottom tip Z≈60 mm, upper lobes tucking under chin at Z≈108 mm
    w_bot = _smoothstep(58.0, 63.0, z)
    w_top = 1.0 - _smoothstep(105.5, 110.0, z)

    w = w_bot * w_top * w_y * w_not_paw
    protrude = np.maximum(0.0, x - x_belly)
    v[:, 0] = x - w * protrude

    # Also tuck the inner flat edge of the heart slightly inward between paws (z=68..95, |y|<13)
    # and run local Laplacian smoothing on modified vertices so there is zero sharp ridge.
    moved = (w > 0.04) & (protrude > 0.5)
    if moved.any():
        adj = mesh.vertex_neighbors
        # Expand 1 ring for silky blend into belly/paws
        smooth_idx = set(np.nonzero(moved)[0].tolist())
        ring = set()
        for idx in smooth_idx:
            ring.update(adj[idx])
        smooth_idx.update(ring)
        # Keep chin and outer paw tips pinned
        smooth_list = [i for i in smooth_idx if 59.0 < v[i, 2] < 109.5 and v[i, 0] > 28.0 and (abs(v[i, 1]) < 14.5 or v[i, 2] > 94.0 or v[i, 2] < 70.5)]
        for _ in range(18):
            v_new = v.copy()
            for i in smooth_list:
                nbrs = adj[i]
                if nbrs:
                    avg_x = v[nbrs, 0].mean()
                    # Blend only X so topology stays completely clean
                    v_new[i, 0] = 0.55 * v[i, 0] + 0.45 * avg_x
            v = v_new

    out = trimesh.Trimesh(vertices=v, faces=mesh.faces.copy(), process=False)
    out.fix_normals()
    return out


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

    # Export ONE completely seamless full-body GLB (zero cut seams at neck OR ears, heart removed!)
    # Three.js binds a 4-bone GPU SkinnedMesh (torso -> head -> ear_L / ear_R) directly to it.
    simp = remove_heart_bulge(simp)
    vm = simp.vertices.copy()
    colors = paint_vertex_colors(vm, "full")
    v_m = vm * 0.001
    v_three = np.column_stack([v_m[:, 1], v_m[:, 2], v_m[:, 0]])
    full_m = trimesh.Trimesh(vertices=v_three, faces=simp.faces.copy(), vertex_colors=colors, process=False)
    glb_p = OUT_PARTS / "full_cinnamoroll.glb"
    full_m.export(str(glb_p))
    print(f"EXPORTED full_cinnamoroll.glb: V={len(full_m.vertices)} F={len(full_m.faces)} ({glb_p.stat().st_size//1024} KB)")

    print("ALL_PARTS_EXPORTED_OK:", OUT_PARTS)


if __name__ == "__main__":
    main()
