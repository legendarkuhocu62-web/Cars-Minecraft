#!/usr/bin/env python3
"""Inspect source OBJ material and UV data without modifying the supplied model."""
import io, json, zipfile
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image, ImageDraw

src=Path("source/Hyundai Sonata 2024 (1).zip")
with zipfile.ZipFile(src) as z:
    names=z.namelist()
    obj_name=next(n for n in names if n.lower().endswith(".obj"))
    obj=z.read(obj_name).decode("utf-8", errors="replace")
    mtl_names=[n for n in names if n.lower().endswith(".mtl")]
    mtl={n:z.read(n).decode("utf-8", errors="replace") for n in mtl_names}
    lines=obj.splitlines()
    counts={"vertices":0,"uvs":0,"normals":0,"faces":0,"objects":0,"groups":0,"usemtl":{}}
    object_stats=[]
    current={"name":"(before first object)","faces":0,"materials":{},"uv_corners":0,"corners":0}
    for line in lines:
        s=line.strip()
        if s.startswith("v "): counts["vertices"]+=1
        elif s.startswith("vt "): counts["uvs"]+=1
        elif s.startswith("vn "): counts["normals"]+=1
        elif s.startswith("o "):
            if current["faces"] or current["name"]!="(before first object)": object_stats.append(current)
            counts["objects"]+=1
            current={"name":s[2:].strip(),"faces":0,"materials":{},"uv_corners":0,"corners":0}
        elif s.startswith("g "): counts["groups"]+=1
        elif s.startswith("usemtl "):
            k=s[7:].strip(); counts["usemtl"][k]=counts["usemtl"].get(k,0)+1
            current["materials"][k]=current["materials"].get(k,0)+1
        elif s.startswith("f "):
            counts["faces"]+=1
            corners=s.split()[1:]
            current["faces"]+=1
            current["corners"]+=len(corners)
            current["uv_corners"]+=sum(1 for corner in corners if len(corner.split("/"))>1 and corner.split("/")[1])
    object_stats.append(current)
    uv_ratio=sum(o["uv_corners"] for o in object_stats)/max(1,sum(o["corners"] for o in object_stats))
    thumbs=[]
    for name in names:
        if name.lower().endswith((".png",".jpg",".jpeg")):
            try:
                im=Image.open(io.BytesIO(z.read(name))).convert("RGB")
                im.thumbnail((260,180))
                thumbs.append((name,im.copy()))
            except Exception:
                pass
    if thumbs:
        cell_w,cell_h=300,225
        sheet=Image.new("RGB",(cell_w*3,cell_h*((len(thumbs)+2)//3)),(35,35,35))
        draw=ImageDraw.Draw(sheet)
        for i,(name,im) in enumerate(thumbs):
            x=(i%3)*cell_w; y=(i//3)*cell_h
            sheet.paste(im,(x+(cell_w-im.width)//2,y+5))
            draw.text((x+8,y+190),name.split("/")[-1][:42],fill="white")
        Path("build").mkdir(exist_ok=True)
        sheet.save("build/sonata-texture-contact-sheet.jpg",quality=88)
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
 "object_stats":object_stats,
 "uv_corner_coverage":uv_ratio,
 "textures":[n for n in names if n.lower().endswith((".png",".jpg",".jpeg",".tga",".bmp"))]
}
Path("build").mkdir(exist_ok=True)
Path("build/sonata-source-material-report.json").write_text(json.dumps(report,indent=2))
print(json.dumps({"obj_counts":counts,"mtl_text":mtl,"textures":report["textures"],"parts":parts[:100]},indent=2))

# Trigger source inspection workflow after workflow registration.
