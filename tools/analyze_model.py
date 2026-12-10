#!/usr/bin/env python3
"""Create a lightweight inventory of the supplied Hyundai Sonata model archive."""
import argparse
import collections
import zipfile
from pathlib import PurePosixPath

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive")
    parser.add_argument("--output", default="reports/model-analysis.md")
    args = parser.parse_args()

    with zipfile.ZipFile(args.archive) as zf:
        entries = zf.infolist()
        obj_files = [x for x in entries if x.filename.lower().endswith(".obj")]
        mtl_files = [x for x in entries if x.filename.lower().endswith(".mtl")]
        textures = [x for x in entries if PurePosixPath(x.filename).suffix.lower() in {".png", ".jpg", ".jpeg", ".tga", ".dds"}]

        lines = [
            "# Hyundai Sonata 2024 — source inventory",
            "",
            f"- Archive: `{args.archive}`",
            f"- Files in archive: {len(entries)}",
            f"- OBJ files: {len(obj_files)}",
            f"- MTL files: {len(mtl_files)}",
            f"- Texture images: {len(textures)}",
            "",
            "## Archive contents",
            "",
            "| File | Uncompressed size |",
            "|---|---:|",
        ]
        for item in entries:
            lines.append(f"| `{item.filename}` | {item.file_size:,} bytes |")

        for obj in obj_files:
            counts = collections.Counter()
            object_names = []
            with zf.open(obj) as stream:
                for raw in stream:
                    line = raw.lstrip()
                    if line.startswith(b"v "):
                        counts["vertices"] += 1
                    elif line.startswith(b"f "):
                        counts["faces"] += 1
                    elif line.startswith(b"o ") or line.startswith(b"g "):
                        name = line[2:].decode("utf-8", "replace").strip()
                        if name:
                            object_names.append(name)
            lines += [
                "",
                f"## OBJ: `{obj.filename}`",
                "",
                f"- Vertices: {counts['vertices']:,}",
                f"- Faces: {counts['faces']:,}",
                f"- Object/group labels: {len(object_names)}",
                "",
                "### Object/group labels",
                "",
            ]
            lines.extend(f"- `{name}`" for name in object_names)

        lines += [
            "",
            "## Notes",
            "",
            "This is an inventory only. It does not yet convert the model, assign Minecraft materials,",
            "or implement vehicle physics, lights, doors, hood, or trunk animations.",
            "",
        ]
    output = PurePosixPath(args.output)
    import os
    os.makedirs(str(output.parent), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Report written to {args.output}")

if __name__ == "__main__":
    main()
