#!/usr/bin/env python3
"""Create a conservative Bedrock cube-geometry prototype from the supplied OBJ.

The source ZIP is read-only. This is a visual blockout, not a final lossless mesh
conversion. Voxel pitch is deliberately configurable so the first artifact stays
small enough for Bedrock geometry limits and quick iteration.
"""
from __future__ import annotations

import argparse
import json
import math
import zipfile
from pathlib import Path

import trimesh


def find_obj(archive: Path) -> tuple[str, bytes]:
    with zipfile.ZipFile(archive) as zf:
        candidates = [i for i in zf.infolist() if i.filename.lower().endswith(".obj")]
        if not candidates:
            raise SystemExit("No OBJ found in source archive")
        info = max(candidates, key=lambda x: x.file_size)
        return info.filename, zf.read(info)


def load_mesh(obj_bytes: bytes):
    loaded = trimesh.load(file_obj=__import__("io").BytesIO(obj_bytes),
                          file_type="obj", force="scene", process=False)
    meshes = []
    if isinstance(loaded, trimesh.Scene):
        meshes = [g for g in loaded.geometry.values()
                  if isinstance(g, trimesh.Trimesh) and len(g.faces)]
        # Scene graph transforms are applied so all groups share OBJ world space.
        transformed = []
        for node in loaded.graph.nodes_geometry:
            transform, geom_name = loaded.graph[node]
            geom = loaded.geometry[geom_name].copy()
            geom.apply_transform(transform)
            if len(geom.faces):
                transformed.append(geom)
        if transformed:
            meshes = transformed
    elif isinstance(loaded, trimesh.Trimesh):
        meshes = [loaded]
    if not meshes:
        raise SystemExit("OBJ parser returned no triangle meshes")
    return trimesh.util.concatenate(meshes)


def greedy_boxes(matrix):
    """Partition occupied voxels into non-overlapping axis-aligned boxes."""
    import numpy as np
    occ = np.asarray(matrix, dtype=bool).copy()
    nx, ny, nz = occ.shape
    boxes = []
    # Grow X, then Z, then Y; deterministic and avoids overlapping boxes.
    for y in range(ny):
        for z in range(nz):
            x = 0
            while x < nx:
                if not occ[x, y, z]:
                    x += 1
                    continue
                x2 = x + 1
                while x2 < nx and occ[x2, y, z]:
                    x2 += 1
                z2 = z + 1
                while z2 < nz and occ[x:x2, y, z2].all():
                    z2 += 1
                y2 = y + 1
                while y2 < ny and occ[x:x2, y2, z:z2].all():
                    y2 += 1
                occ[x:x2, y:y2, z:z2] = False
                boxes.append((x, y, z, x2-x, y2-y, z2-z))
                x = x2
    return boxes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archive")
    ap.add_argument("--out", default="build/bedrock-prototype")
    ap.add_argument("--pitch", type=float, default=75.0,
                    help="voxel pitch in source OBJ units (source appears millimeter-scaled)")
    ap.add_argument("--max-cubes", type=int, default=1800)
    args = ap.parse_args()

    import numpy as np
    archive = Path(args.archive)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    obj_name, obj_bytes = find_obj(archive)
    mesh = load_mesh(obj_bytes)
    bounds = mesh.bounds
    extent = bounds[1] - bounds[0]

    # Subdivide surface into a sparse voxel shell. Avoid filling the cabin/body:
    # the shell representation preserves visible contours and remains lightweight.
    vox = mesh.voxelized(pitch=args.pitch, method="subdivide")
    points = vox.points
    if len(points) == 0:
        raise SystemExit("Voxelization produced no occupied cells")

    # Convert voxel centers to a dense occupancy grid in world coordinates.
    origin = vox.bounds[0] + args.pitch / 2
    indices = np.rint((points - origin) / args.pitch).astype(int)
    shape = indices.max(axis=0) + 1
    occupancy = np.zeros(shape, dtype=bool)
    occupancy[indices[:, 0], indices[:, 1], indices[:, 2]] = True

    # Bedrock geometry uses 16 model units per block. Source units are mm.
    # Center length/width, put the bottom of the car on Y=0, map source Y to vertical.
    scale = 16.0 / 1000.0
    x_mid = (bounds[0, 0] + bounds[1, 0]) / 2
    z_mid = (bounds[0, 2] + bounds[1, 2]) / 2
    y_floor = bounds[0, 1]

    boxes = greedy_boxes(occupancy)
    if len(boxes) > args.max_cubes:
        raise SystemExit(
            f"Prototype needs {len(boxes)} cubes, above safety cap {args.max_cubes}. "
            "Increase --pitch to reduce complexity."
        )

    cubes = []
    for ix, iy, iz, sx, sy, sz in boxes:
        # occupancy axes follow source X/Y/Z. Bedrock uses X/Y/Z as well.
        min_x = origin[0] + ix * args.pitch
        min_y = origin[1] + iy * args.pitch
        min_z = origin[2] + iz * args.pitch
        pos = [
            round((min_x - x_mid) * scale, 4),
            round((min_y - y_floor) * scale, 4),
            round((min_z - z_mid) * scale, 4),
        ]
        size = [round(sx * args.pitch * scale, 4),
                round(sy * args.pitch * scale, 4),
                round(sz * args.pitch * scale, 4)]
        cubes.append({"origin": pos, "size": size, "uv": [0, 0]})

    geometry = {
        "format_version": "1.21.0",
        "minecraft:geometry": [{
            "description": {
                "identifier": "geometry.sonata_2024.prototype",
                "texture_width": 64,
                "texture_height": 64,
                "visible_bounds_width": 7.0,
                "visible_bounds_height": 3.0,
                "visible_bounds_offset": [0, 1.0, 0]
            },
            "bones": [{
                "name": "root",
                "pivot": [0, 0, 0],
                "cubes": cubes
            }]
        }]
    }
    (out / "sonata.prototype.geo.json").write_text(
        json.dumps(geometry, separators=(",", ":")), encoding="utf-8"
    )
    report = {
        "source_obj": obj_name,
        "source_bounds_units": bounds.tolist(),
        "source_extent_units": extent.tolist(),
        "voxel_pitch_source_units": args.pitch,
        "occupied_voxels": int(len(points)),
        "greedy_cubes": len(cubes),
        "bedrock_dimensions_model_units": [round(float(v) * scale, 3) for v in extent],
        "note": "Prototype is a voxelized surface blockout; not final texture-mapped geometry or a playable vehicle."
    }
    (out / "prototype-report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
