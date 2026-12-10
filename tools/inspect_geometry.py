#!/usr/bin/env python3
"""Inspect OBJ object/group bounds and face counts without modifying the source model."""
import argparse
import csv
import json
import math
import zipfile
from collections import defaultdict
from pathlib import PurePosixPath

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archive")
    ap.add_argument("--out", default="reports/geometry")
    args = ap.parse_args()

    import os
    os.makedirs(args.out, exist_ok=True)
    with zipfile.ZipFile(args.archive) as zf:
        obj_infos = [i for i in zf.infolist() if i.filename.lower().endswith(".obj")]
        if not obj_infos:
            raise SystemExit("No OBJ file found in source archive")
        obj = max(obj_infos, key=lambda i: i.file_size)
        vertices = []
        groups = {}
        current = "(default)"
        def bucket(name):
            if name not in groups:
                groups[name] = {
                    "faces": 0, "indices": 0,
                    "min": [math.inf, math.inf, math.inf],
                    "max": [-math.inf, -math.inf, -math.inf],
                }
            return groups[name]
        bucket(current)

        with zf.open(obj) as stream:
            for raw in stream:
                line = raw.decode("utf-8", "replace").strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("v "):
                    parts = line.split()
                    if len(parts) >= 4:
                        try:
                            vertices.append((float(parts[1]), float(parts[2]), float(parts[3])))
                        except ValueError:
                            pass
                elif line.startswith("o ") or line.startswith("g "):
                    name = line[2:].strip() or "(unnamed)"
                    current = name
                    bucket(current)
                elif line.startswith("f "):
                    parts = line.split()[1:]
                    b = bucket(current)
                    b["faces"] += 1
                    for token in parts:
                        raw_index = token.split("/", 1)[0]
                        try:
                            idx = int(raw_index)
                        except ValueError:
                            continue
                        idx = idx - 1 if idx > 0 else len(vertices) + idx
                        if idx < 0 or idx >= len(vertices):
                            continue
                        x, y, z = vertices[idx]
                        for axis, value in enumerate((x, y, z)):
                            b["min"][axis] = min(b["min"][axis], value)
                            b["max"][axis] = max(b["max"][axis], value)
                        b["indices"] += 1

        rows = []
        for name, b in groups.items():
            if b["indices"] == 0:
                continue
            extent = [b["max"][i] - b["min"][i] for i in range(3)]
            center = [(b["max"][i] + b["min"][i]) / 2 for i in range(3)]
            rows.append({
                "name": name, "faces": b["faces"], "referenced_vertices": b["indices"],
                "min_x": b["min"][0], "min_y": b["min"][1], "min_z": b["min"][2],
                "max_x": b["max"][0], "max_y": b["max"][1], "max_z": b["max"][2],
                "size_x": extent[0], "size_y": extent[1], "size_z": extent[2],
                "center_x": center[0], "center_y": center[1], "center_z": center[2],
            })
        rows.sort(key=lambda r: r["faces"], reverse=True)
        csv_path = os.path.join(args.out, "object-bounds.csv")
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["name", "faces"])
            writer.writeheader()
            writer.writerows(rows)

        mtl_infos = [i for i in zf.infolist() if i.filename.lower().endswith(".mtl")]
        texture_infos = [i for i in zf.infolist() if PurePosixPath(i.filename).suffix.lower() in {".png", ".jpg", ".jpeg", ".tga", ".dds"}]
        report = {
            "obj_file": obj.filename,
            "obj_uncompressed_bytes": obj.file_size,
            "vertex_records": len(vertices),
            "objects_with_faces": len(rows),
            "total_faces": sum(r["faces"] for r in rows),
            "mtl_files": [i.filename for i in mtl_infos],
            "textures": [{"file": i.filename, "bytes": i.file_size} for i in texture_infos],
            "largest_objects": rows[:20],
            "notes": [
                "Bounds are calculated from vertices referenced by faces in each OBJ object/group.",
                "OBJ object labels are not semantic; doors, hood and trunk still require visual identification.",
                "The source archive is read-only and is not modified."
            ]
        }
        with open(os.path.join(args.out, "geometry-summary.json"), "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
        with open(os.path.join(args.out, "README.md"), "w", encoding="utf-8") as f:
            f.write("# Sonata geometry inspection\n\n")
            f.write(f"- OBJ: `{obj.filename}`\n- Vertex records: {len(vertices):,}\n")
            f.write(f"- Groups with faces: {len(rows)}\n- Total faces: {report['total_faces']:,}\n\n")
            f.write("See `object-bounds.csv` for per-group dimensions and `geometry-summary.json` for texture inventory.\n")
            f.write("\nObject names are generic; do not assume any group is a door/hood/trunk without visual verification.\n")
        print(f"Inspected {len(rows)} groups, {report['total_faces']:,} faces; wrote {args.out}")

if __name__ == "__main__":
    main()
