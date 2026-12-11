#!/usr/bin/env python3
"""Inspect source textures and whether the FBX export retains UV coordinates."""
import json, subprocess, zipfile
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw

archive = Path("source/Hyundai Sonata 2024 (1).zip")
out = Path("build")
out.mkdir(exist_ok=True)
with zipfile.ZipFile(archive) as z:
    fbx_names = [n for n in z.namelist() if n.lower().endswith(".fbx")]
    if not fbx_names:
        raise SystemExit("No FBX file found in source archive")
    fbx_name = fbx_names[0]
    fbx_path = out / "source_model.fbx"
    fbx_path.write_bytes(z.read(fbx_name))
    texture_names = [n for n in z.namelist() if n.lower().endswith((".jpg", ".jpeg", ".png", ".tga", ".bmp"))]
    texture_info = []
    thumbs = []
    for name in texture_names:
        data = z.read(name)
        target = out / Path(name).name
        target.write_bytes(data)
        try:
            im = Image.open(target).convert("RGB")
            texture_info.append({"name": name, "bytes": len(data), "width": im.width, "height": im.height, "format": Image.open(target).format})
            thumb = ImageOps.contain(im, (320, 220))
            tile = Image.new("RGB", (360, 270), "white")
            tile.paste(thumb, ((360-thumb.width)//2, 8))
            ImageDraw.Draw(tile).text((8, 238), f"{Path(name).name}  {im.width}x{im.height}", fill="black")
            thumbs.append(tile)
        except Exception as e:
            texture_info.append({"name": name, "bytes": len(data), "error": str(e)})
    if thumbs:
        cols = 3
        rows = (len(thumbs)+cols-1)//cols
        sheet = Image.new("RGB", (cols*360, rows*270), "#dddddd")
        for i, tile in enumerate(thumbs):
            sheet.paste(tile, ((i%cols)*360, (i//cols)*270))
        sheet.save(out / "sonata-texture-contact-sheet.jpg", quality=90)

info = subprocess.run(["assimp", "info", str(fbx_path)], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
(out / "sonata-fbx-material-report.txt").write_text(info.stdout, encoding="utf-8")
gltf_path = out / "sonata-uv-inspection.gltf"
export = subprocess.run(["assimp", "export", str(fbx_path), str(gltf_path), "-f", "gltf"], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
uv_summary = {"export_exit_code": export.returncode, "export_log": export.stdout[-3000:], "meshes": [], "uv_accessor_count": 0}
glb_path = out / "sonata-fbx-uv-preserved.glb"
glb_export = subprocess.run(["assimp", "export", str(fbx_path), str(glb_path), "-f", "glb2"], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
glb_summary = {"exit_code": glb_export.returncode, "log": glb_export.stdout[-3000:], "bytes": glb_path.stat().st_size if glb_path.exists() else 0}
if export.returncode == 0 and gltf_path.exists():
    gltf = json.loads(gltf_path.read_text(encoding="utf-8"))
    accessors = gltf.get("accessors", [])
    for mi, mesh in enumerate(gltf.get("meshes", [])):
        for pi, prim in enumerate(mesh.get("primitives", [])):
            attrs = prim.get("attributes", {})
            uv_index = attrs.get("TEXCOORD_0")
            uv_count = accessors[uv_index].get("count", 0) if uv_index is not None else 0
            uv_summary["meshes"].append({"mesh_index": mi, "primitive_index": pi, "name": mesh.get("name", ""), "vertex_count": accessors[attrs["POSITION"]]["count"] if "POSITION" in attrs else None, "has_uv0": uv_index is not None, "uv_count": uv_count})
            uv_summary["uv_accessor_count"] += int(uv_index is not None)
summary = {
    "fbx_path_in_archive": fbx_name,
    "fbx_bytes": len(fbx_path.read_bytes()),
    "audit_scope": "Compare FBX-exported UV accessors and material/texture references against the OBJ audit; no source files are modified.",
    "texture_files": texture_info,
    "texture_count": len(texture_info),
    "assimp_exit_code": info.returncode,
    "assimp_nodes_meshes_materials": [line.strip() for line in info.stdout.splitlines() if any(k in line for k in ("Nodes:", "Meshes:", "Materials:", "Textures (embed.):", "Vertices:", "Faces:"))],
    "uv_inspection": uv_summary,
    "glb_export": glb_summary,
}
(out / "sonata-texture-uv-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(json.dumps(summary, indent=2))
if info.returncode or export.returncode or glb_export.returncode:
    raise SystemExit(1)
