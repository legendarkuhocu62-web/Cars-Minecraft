#!/usr/bin/env python3
"""Inspect source OBJ material and UV data without modifying the supplied model."""
import io, json, zipfile
from pathlib import Path
import numpy as np
import trimesh

src=Path("source/Hyundai Sonata 2024 (1).zip")
with zipfile.ZipFile(src) as z:
    names=z.namelist()
    obj_name=next(n for n in names if n.lower().endswith(".obj"))
    obj=z.read(obj_name).decode("utf-8", errors="replace")
    mtl_names=[n for n in names if n.lower().endswith(".mtl")]
    mtl={n:z.read(n).decode("utf-8", errors="replace") for n in mtl_names}
    lines=obj.splitlines()
    counts={"vertices":0,"uvs":0,"normals":0,"faces":0,"objects":0,"groups":0,"usemtl":{}}
    for line in lines:
        s=line.strip()
        if s.startswith("v "): counts["vertices"]+=1
        elif s.startswith("vt "): counts["uvs"]+=1
        elif s.startswith("vn "): counts["normals"]+=1
        elif s.startswith("f "): counts["faces"]+=1
        elif s.startswith("o "): counts["objects"]+=1
        elif s.startswith("g "): counts["groups"]+=1
        elif s.startswith("usemtl "):
            k=s[7:].strip(); counts["usemtl"][k]=counts["usemtl"].get(k,0)+1
    scene=trimesh.load(io.BytesIO(obj.encode()), file_type="obj", force="scene", process=False)
    parts=[]
    if isinstance(scene,trimesh.Scene):
        for node in scene.graph.nodes_geometry:
            transform, geom_name=scene.graph[node]
            m=scene.geometry[geom_name]
            vis=m.visual
            uv=getattr(vis,"uv",None)
            mat=getattr(vis,"material",None)
            parts.append({
              "node":str(node),"geometry":str(geom_name),"vertices":len(m.vertices),"faces":len(m.faces),
              "visual_kind":getattr(vis,"kind",None),
              "uv_shape":list(uv.shape) if uv is not None else None,
              "material_name":getattr(mat,"name",None) if mat else None,
              "material_image":bool(getattr(mat,"image",None)) if mat else False,
              "material_base_color":np.asarray(getattr(mat,"baseColorFactor",[])).tolist() if mat is not None and getattr(mat,"baseColorFactor",None) is not None else None
            })
report={
 "archive_files":[n for n in names if not n.endswith("/")],
 "obj_path":obj_name,"obj_counts":counts,
 "mtl_text":mtl,
 "parts":parts,
 "textures":[n for n in names if n.lower().endswith((".png",".jpg",".jpeg",".tga",".bmp"))]
}
Path("build").mkdir(exist_ok=True)
Path("build/sonata-source-material-report.json").write_text(json.dumps(report,indent=2))
print(json.dumps({"obj_counts":counts,"mtl_text":mtl,"textures":report["textures"],"parts":parts[:100]},indent=2))

# Trigger source inspection workflow after workflow registration.
