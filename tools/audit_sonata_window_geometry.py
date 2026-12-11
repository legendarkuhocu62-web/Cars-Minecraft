#!/usr/bin/env python3
"""Measure candidate roof/window OBJ groups without changing the source model."""
import json, zipfile
from pathlib import Path
import numpy as np

SRC=Path("source/Hyundai Sonata 2024 (1).zip")
OUT=Path("build/sonata-window-geometry-audit")
OUT.mkdir(parents=True,exist_ok=True)
TARGET={f"desirefx_me_{i:03d}" for i in range(70,82)} | {"desirefx_me_027"}
with zipfile.ZipFile(SRC) as z:
    obj=next(n for n in z.namelist() if n.lower().endswith(".obj"))
    vertices=[]; uvs=[]; groups={}; active=None
    for raw in z.open(obj):
        s=raw.decode("utf-8","replace").strip()
        if not s: continue
        if s.startswith("v "):
            p=s.split(); vertices.append([float(p[1]),float(p[2]),float(p[3])])
        elif s.startswith("vt "):
            p=s.split(); uvs.append([float(p[1]),float(p[2])])
        elif s.startswith(("o ","g ")):
            active=s[2:].strip()
            if active in TARGET: groups.setdefault(active,[])
        elif s.startswith("f ") and active in TARGET:
            face=[]
            for tok in s.split()[1:]:
                b=tok.split("/")
                vi=int(b[0]); vi=vi-1 if vi>0 else len(vertices)+vi
                ti=None
                if len(b)>1 and b[1]:
                    ti=int(b[1]); ti=ti-1 if ti>0 else len(uvs)+ti
                face.append((vi,ti))
            if len(face)>=3: groups[active].append(face)
V=np.asarray(vertices,dtype=np.float64)
report=[]
for name,polys in sorted(groups.items()):
    used=set(); uv_count=0; corner_count=0; tri_count=0; area=0.0
    for poly in polys:
        ids=[x[0] for x in poly]
        used.update(ids)
        uv_count+=sum(t is not None and 0<=t<len(uvs) for _,t in poly)
        corner_count+=len(poly)
        p=V[ids]
        for j in range(1,len(ids)-1):
            area+=np.linalg.norm(np.cross(p[j]-p[0],p[j+1]-p[0]))*.5
            tri_count+=1
    pts=V[np.array(sorted(used),dtype=np.int64)] if used else np.empty((0,3))
    if len(pts):
        lo=pts.min(axis=0); hi=pts.max(axis=0)
        bounds={"min":[round(float(x),5) for x in lo],"max":[round(float(x),5) for x in hi],"size":[round(float(x),5) for x in hi-lo],"center":[round(float(x),5) for x in (lo+hi)/2]}
    else: bounds={}
    report.append({"group":name,"polygons":len(polys),"triangles":tri_count,"unique_vertices":len(used),"uv_corner_coverage":round(uv_count/max(corner_count,1),4),"surface_area_source_units2":round(float(area),5),"bounds":bounds})
payload={"source_obj":obj,"axis_note":"OBJ X=length, Y=height, Z=width; original coordinates, no transforms applied","candidate_groups":report,"warning":"Geometry statistics help distinguish panels from trim but do not alone prove a part's semantic identity. No source geometry or materials were modified."}
(OUT/"candidate-geometry-audit.json").write_text(json.dumps(payload,indent=2))
lines=["group | faces | triangles | vertices | UV coverage | surface area | X size | Y size | Z size","---|---:|---:|---:|---:|---:|---:|---:|---:"]
for x in report:
    b=x["bounds"]; size=b.get("size",[0,0,0])
    lines.append(f'{x["group"]} | {x["polygons"]} | {x["triangles"]} | {x["unique_vertices"]} | {x["uv_corner_coverage"]:.0%} | {x["surface_area_source_units2"]} | {size[0]} | {size[1]} | {size[2]}')
(OUT/"candidate-geometry-summary.txt").write_text("\n".join(lines))
print("\n".join(lines))

# Analyze boundary loops in the original main body shell. Window apertures,
# door openings and wheel arches appear as open edge loops; their coordinates
# are the source geometry to use if real glass panes must be reconstructed.
from collections import defaultdict, deque
body_faces=groups.get("desirefx_me_027",[])
edge_counts=defaultdict(int)
for poly in body_faces:
    ids=[vi for vi,_ in poly]
    for j in range(1,len(ids)-1):
        tri=(ids[0],ids[j],ids[j+1])
        for a,b in ((tri[0],tri[1]),(tri[1],tri[2]),(tri[2],tri[0])):
            edge_counts[tuple(sorted((a,b)))]+=1
boundary=[e for e,n in edge_counts.items() if n==1]
adj=defaultdict(set)
for a,b in boundary:
    adj[a].add(b); adj[b].add(a)
seen=set(); loops=[]
for start in adj:
    if start in seen: continue
    stack=[start]; comp=set()
    while stack:
        v=stack.pop()
        if v in comp: continue
        comp.add(v); seen.add(v); stack.extend(adj[v]-comp)
    if len(comp)<8: continue
    pts=V[np.asarray(sorted(comp),dtype=np.int64)]
    lo=pts.min(0); hi=pts.max(0); size=hi-lo; center=(lo+hi)/2
    loops.append({"vertices":len(comp),"min":[round(float(x),2) for x in lo],
      "max":[round(float(x),2) for x in hi],"size":[round(float(x),2) for x in size],
      "center":[round(float(x),2) for x in center],
      "likely_window_zone":bool(center[1]>750 and size[0]>100 and size[2]>500)})
loops.sort(key=lambda x:(-x["vertices"],-x["size"][2]))
payload["main_body_boundary_components"]=loops
payload["boundary_edge_count"]=len(boundary)
payload["boundary_note"]="Connected components of single-use edges in the triangulated main body shell. Components are geometric openings/seams, not automatically semantic window labels."
(OUT/"candidate-geometry-audit.json").write_text(json.dumps(payload,indent=2))
(OUT/"body-boundary-components.json").write_text(json.dumps(loops,indent=2))
print("Main body boundary components:",len(loops))
for x in loops[:80]:
    print(x)
