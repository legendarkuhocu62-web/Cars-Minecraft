#!/usr/bin/env python3
"""Read FBX material and texture references from the supplied archive without modifying it."""
import json, subprocess, zipfile
from pathlib import Path

archive = Path("source/Hyundai Sonata 2024 (1).zip")
out = Path("build")
out.mkdir(exist_ok=True)
with zipfile.ZipFile(archive) as z:
    fbx_name = next(n for n in z.namelist() if n.lower().endswith(".fbx"))
    fbx_path = out / "source_model.fbx"
    fbx_path.write_bytes(z.read(fbx_name))
    texture_files = [n for n in z.namelist() if n.lower().endswith((".jpg",".jpeg",".png",".tga",".bmp"))]

p = subprocess.run(["assimp", "info", str(fbx_path)], text=True, stdout=subprocess.PIPE,
                   stderr=subprocess.STDOUT, timeout=600)
report = p.stdout
(out / "sonata-fbx-material-report.txt").write_text(report, encoding="utf-8")
lines = report.splitlines()
material_lines = [line for line in lines if any(k in line.lower() for k in
                  ("material", "texture", "diffuse", "normal", "specular", "opacity", "shininess"))]
summary = {
    "fbx_path_in_archive": fbx_name,
    "texture_files_in_archive": texture_files,
    "assimp_exit_code": p.returncode,
    "material_texture_related_lines": material_lines,
    "report_line_count": len(lines),
    "report_preview": lines[:180],
}
(out / "sonata-fbx-material-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(json.dumps(summary, indent=2))
if p.returncode != 0:
    raise SystemExit(p.returncode)
