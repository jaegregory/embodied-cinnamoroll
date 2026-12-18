"""Normalize (200 mm, +X fwd, +Y left, +Z up), vertex-paint, and export the clean
MakerWorld sitting Cinnamoroll STL (model 1626513, no heart, no base disc) into:
  - assets/cinnamoroll_clean_200mm.stl          (for GPT R4/R5 2 mm SDF slicing)
  - assets/cinnamoroll_parts/full_cinnamoroll.glb (for Three.js 4-bone SkinnedMesh)
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import trimesh


REPO = Path(__file__).resolve().parents[1]
RAW_STL = REPO / "assets" / "cinnamoroll_clean" / "obj_1_result.obj.stl"
OUT_STL_200 = REPO / "assets" / "cinnamoroll_clean_200mm.stl"
OUT_PARTS = REPO / "assets" / "cinnamoroll_parts"


def load_and_normalize_200mm(path: Path) -> trimesh.Trimesh:
    """Load clean STL (already +X fwd, +Y left, +Z up), scale to 200 mm tall, center torso."""
    m = trimesh.load(str(path), force="mesh")
    v = m.vertices.copy()
    v[:, 2] -= v[:, 2].min()
    scale = 200.0 / v[:, 2].max()
    v *= scale
    v[:, 0] -= 0.5 * (v[:, 0].min() + v[:, 0].max())
    v[:, 1] -= 0.5 * (v[:, 1].min() + v[:, 1].max())
    # Align Y center specifically to the sitting torso (z in 30..75 mm)
    tm = (v[:, 2] > 30.0) & (v[:, 2] < 75.0) & (np.abs(v[:, 1]) < 90.0)
    if tm.any():
        v[:, 1] -= 0.5 * (v[tm, 1].min() + v[tm, 1].max())
    return trimesh.Trimesh(vertices=v, faces=m.faces.copy(), process=False)


def paint_vertex_colors(verts_mm: np.ndarray, normals: np.ndarray) -> np.ndarray:
    """Apply crisp Sanrio vertex colors matched to the sculpted ridges of model 1626513."""
    n = len(verts_mm)
    cols = np.tile(np.array([253, 253, 255, 255], dtype=np.float32), (n, 1))
    x, y, z = verts_mm[:, 0], verts_mm[:, 1], verts_mm[:, 2]
    front = (x > 40.0) & (normals[:, 0] > 0.15)

    blue_eye = np.array([58, 166, 242, 255], dtype=np.float32)
    blue_mouth = np.array([68, 168, 240, 255], dtype=np.float32)
    pink_blush = np.array([255, 168, 194, 255], dtype=np.float32)

    # Exact sculpted tilted eyes from clean_face_grid.png (200 mm frame)
    eyes = [
        # (yc, zc, ry, rz, tilt_deg, gy, gz)
        (-43.5, 136.5, 8.6, 12.6, -7.0, -41.0, 142.2),  # Right eye (-Y)
        (+50.5, 128.5, 8.3, 12.3, +5.0, +48.0, 134.2),  # Left eye (+Y)
    ]
    for yc, zc, ry, rz, tilt_deg, gy, gz in eyes:
        th = np.radians(tilt_deg)
        dy, dz = y - yc, z - zc
        yr = dy * np.cos(th) - dz * np.sin(th)
        zr = dy * np.sin(th) + dz * np.cos(th)
        de = (yr / ry) ** 2 + (zr / rz) ** 2
        cols[front & (de < 1.0)] = blue_eye
        dg = ((y - gy) / 2.6) ** 2 + ((z - gz) / 3.0) ** 2
        cols[front & (dg < 1.0)] = [255, 255, 255, 255]

    # Soft feathered sculpted blush ovals
    blushes = [
        (-57.5, 117.0, 14.5, 10.5),
        (+61.5, 107.0, 15.0, 11.0),
    ]
    for yc, zc, ry, rz in blushes:
        db = ((y - yc) / ry) ** 2 + ((z - zc) / rz) ** 2
        bw = np.clip(1.0 - db, 0.0, 1.0) ** 1.4
        mask = front & (bw > 0.02)
        cols[mask] = cols[mask] * (1.0 - 0.72 * bw[mask, None]) + pink_blush * (0.72 * bw[mask, None])

    # Crisp sculpted "w" mouth (two arcs meeting at y=+2, z=119)
    mouth_mask = np.zeros(n, dtype=bool)
    for yc, zc, r, zmax in [(-6.8, 119.5, 7.2, 120.8), (+10.8, 118.5, 7.2, 119.8)]:
        dm = np.sqrt((y - yc) ** 2 + (z - zc) ** 2)
        mouth_mask |= front & (x > 55.0) & (np.abs(dm - r) < 2.15) & (z <= zmax)
    cols[mouth_mask] = blue_mouth

    return np.clip(cols, 0, 255).astype(np.uint8)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep-ratio", type=float, default=0.28, help="Decimation ratio (0.28 -> ~88k tris)")
    args = ap.parse_args()

    OUT_PARTS.mkdir(parents=True, exist_ok=True)
    print(f"Loading clean STL: {RAW_STL}")
    mesh = load_and_normalize_200mm(RAW_STL)
    mesh.export(str(OUT_STL_200))
    print(f"EXPORTED 200mm STL: {OUT_STL_200} (V={len(mesh.vertices)}, F={len(mesh.faces)})")

    print(f"Simplifying mesh (target_reduction={1.0 - args.keep_ratio:.2f})...")
    simp = mesh.simplify_quadric_decimation(face_count=int(len(mesh.faces) * args.keep_ratio))
    simp.fix_normals()
    vm = simp.vertices.copy()
    colors = paint_vertex_colors(vm, simp.vertex_normals)

    # MJ (+x fwd, +y left, +z up) -> Three.js (+z fwd, +x left, +y up) in meters
    v_m = vm * 0.001
    v_three = np.column_stack([v_m[:, 1], v_m[:, 2], v_m[:, 0]])
    full_m = trimesh.Trimesh(vertices=v_three, faces=simp.faces.copy(), vertex_colors=colors, process=False)
    glb_p = OUT_PARTS / "full_cinnamoroll.glb"
    full_m.export(str(glb_p))
    print(f"EXPORTED full_cinnamoroll.glb: V={len(full_m.vertices)} F={len(full_m.faces)} ({glb_p.stat().st_size//1024} KB)")


if __name__ == "__main__":
    main()
