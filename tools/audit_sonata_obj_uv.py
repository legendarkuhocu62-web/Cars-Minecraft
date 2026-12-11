#!/usr/bin/env python3
"""Audit UV coverage, material tags and bounds per named OBJ object."""
import csv, json, zipfile
from collections import defaultdict
from pathlib import Path

src=Path("source/Hyundai Sonata 2024 (1).zip")
out=Path("build"); out.mkdir(exist_ok=True)
with zipfile.ZipFile(src) as z:
    obj_name=next(n for n in z.namelist() if n.lower().endswith(".obj"))
    verts=[]; uvs=[]; objects={}; current="(default)"; material="(none)"
    def rec():
        return objects.setdefault(current,{"vertices":set(),"face_count":0,"corners":0,"uv_corners":0,"materials":defaultdict(int),"uv_ids":set()})
    for raw in z.open(obj_name):
        s=raw.decode("utf-8","replace").strip()
        if not s or s.startswith("#"): continue
        if s.startswith("v "):
            p=s.split(); verts.append([float(p[1]),float(p[2]),float(p[3])])
        elif s.startswith("vt "):
            p=s.split(); uvs.append([float(p[1]),float(p[2])])
        elif s.startswith(("o ","g ")):
            current=s[2:].strip() or "(unnamed)"
        elif s.startswith("usemtl "):
            material=s[7:].strip()
        elif s.startswith("f "):
            r=rec(); r["face_count"]+=1; r["materials"][material]+=1
            for token in s.split()[1:]:
                bits=token.split("/")
                vi=int(bits[0]); vi=vi-1 if vi>0 else len(verts)+vi
                if 0<=vi<len(verts): r["vertices"].add(vi)
                r["corners"]+=1
                if len(bits)>1 and bits[1]:
                    ti=int(bits[1]); ti=ti-1 if ti>0 else len(uvs)+ti
                    if 0<=ti<len(uvs): r["uv_corners"]+=1; r["uv_ids"].add(ti)
V=verts; T=uvs
rows=[]
for name,r in objects.items():
    ids=list(r["vertices"])
    if ids:
        bmin=[min(V[i][a] for i in ids) for a in range(3)]; bmax=[max(V[i][a] for i in ids) for a in range(3)]; center=[(bmin[a]+bmax[a])/2 for a in range(3)]; size=[bmax[a]-bmin[a] for a in range(3)]
    else: bmin=bmax=center=size=[0.0,0.0,0.0]
    tids=list(r["uv_ids"])
    uvmin=[min(T[i][a] for i in tids) for a in range(2)] if tids else [None,None]
    uvmax=[max(T[i][a] for i in tids) for a in range(2)] if tids else [None,None]
    rows.append({"object":name,"faces":r["face_count"],"unique_vertices":len(ids),"face_corners":r["corners"],"uv_corners":r["uv_corners"],"uv_coverage":round(r["uv_corners"]/r["corners"],5) if r["corners"] else 0,"unique_uv_indices":len(tids),"uv_status":"no_uv" if not tids else ("degenerate_single_point" if len(tids)==1 else "mapped"),"materials":";".join(f"{k}:{v}" for k,v in r["materials"].items()),"x_min":bmin[0],"y_min":bmin[1],"z_min":bmin[2],"x_max":bmax[0],"y_max":bmax[1],"z_max":bmax[2],"center_x":center[0],"center_y":center[1],"center_z":center[2],"size_x":size[0],"size_y":size[1],"size_z":size[2],"uv_min_u":uvmin[0],"uv_min_v":uvmin[1],"uv_max_u":uvmax[0],"uv_max_v":uvmax[1]})
rows.sort(key=lambda x:x["object"])
with (out/"sonata-obj-object-uv-audit.csv").open("w",newline="",encoding="utf-8") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
summary={"obj_path":obj_name,"object_count":len(rows),"vertices":len(V),"uv_coordinates":len(T),"faces":sum(x["faces"] for x in rows),"face_corners":sum(x["face_corners"] for x in rows),"uv_corners":sum(x["uv_corners"] for x in rows),"overall_uv_coverage":round(sum(x["uv_corners"] for x in rows)/sum(x["face_corners"] for x in rows),6),"objects_without_uv":[x["object"] for x in rows if x["unique_uv_indices"]==0],"objects_with_degenerate_single_point_uv":[x["object"] for x in rows if x["unique_uv_indices"]==1],"objects_with_multi_point_uv":[{"object":x["object"],"unique_uv_indices":x["unique_uv_indices"],"uv_bounds":[x["uv_min_u"],x["uv_min_v"],x["uv_max_u"],x["uv_max_v"]]} for x in rows if x["unique_uv_indices"]>1],"material_names":sorted({m.split(":")[0] for x in rows for m in x["materials"].split(";")})}
(out/"sonata-obj-object-uv-summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
print(json.dumps(summary,indent=2))

# Trigger complete per-object UV audit after the parser validation pass.
