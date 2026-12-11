#!/usr/bin/env python3
"""Split candidate window/roof OBJ groups into vertex-connected components."""
import json, zipfile
from pathlib import Path
from collections import defaultdict
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

SRC=Path("source/Hyundai Sonata 2024 (1).zip")
OUT=Path("build/sonata-window-components")
OUT.mkdir(parents=True,exist_ok=True)
TARGET={f"desirefx_me_{i:03d}" for i in range(70,82)}
with zipfile.ZipFile(SRC) as z:
    obj=next(n for n in z.namelist() if n.lower().endswith(".obj"))
    vertices=[]; groups={}; active=None
    for raw in z.open(obj):
        s=raw.decode("utf-8","replace").strip()
        if not s: continue
        if s.startswith("v "):
            p=s.split(); vertices.append([float(p[1]),float(p[2]),float(p[3])])
        elif s.startswith(("o ","g ")):
            active=s[2:].strip()
            if active in TARGET: groups.setdefault(active,[])
        elif s.startswith("f ") and active in TARGET:
            ids=[]
            for tok in s.split()[1:]:
                v=int(tok.split("/")[0]); ids.append(v-1 if v>0 else len(vertices)+v)
            if len(ids)>=3: groups[active].append(ids)
V=np.asarray(vertices,dtype=np.float64)
all_report=[]
for group,polys in sorted(groups.items()):
    parent={}
    def find(x):
        parent.setdefault(x,x)
        while parent[x]!=x:
            parent[x]=parent[parent[x]]
            x=parent[x]
        return x
    def union(a,b):
        ra,rb=find(a),find(b)
        if ra!=rb: parent[rb]=ra
    for poly in polys:
        for v in poly: find(v)
        for v in poly[1:]: union(poly[0],v)
    buckets=defaultdict(list)
    for fi,poly in enumerate(polys):
        buckets[find(poly[0])].append(fi)
    comps=[]
    for root,face_ids in buckets.items():
        used=sorted({v for fi in face_ids for v in polys[fi]})
        pts=V[np.asarray(used,dtype=np.int64)]
        lo,hi=pts.min(axis=0),pts.max(axis=0)
        area=0.0; centroids=[]
        for fi in face_ids:
            p=V[np.asarray(polys[fi],dtype=np.int64)]
            for j in range(1,len(p)-1):
                cross=np.cross(p[j]-p[0],p[j+1]-p[0])
                area+=np.linalg.norm(cross)*.5
                centroids.append((p[0]+p[j]+p[j+1])/3)
        c=np.mean(centroids,axis=0) if centroids else pts.mean(axis=0)
        comps.append({"component":0,"faces":len(face_ids),"vertices":len(used),
          "area":round(float(area),5),"bounds_min":[round(float(x),5) for x in lo],
          "bounds_max":[round(float(x),5) for x in hi],
          "size":[round(float(x),5) for x in hi-lo],
          "center":[round(float(x),5) for x in c],
          "_face_ids":face_ids})
    comps.sort(key=lambda x:(-x["faces"],-x["area"]))
    for i,c in enumerate(comps,1): c["component"]=i
    all_report.append({"group":group,"component_count":len(comps),
       "components":[{k:v for k,v in c.items() if not k.startswith("_")} for c in comps]})
    # Render largest components in their original shared coordinates.
    shown=[c for c in comps if c["faces"]>=8][:12]
    if shown:
        cols=3; rows=(len(shown)+cols-1)//cols
        fig=plt.figure(figsize=(15,rows*4.2))
        for k,c in enumerate(shown):
            ax=fig.add_subplot(rows,cols,k+1,projection="3d")
            tris=[]
            for fi in c["_face_ids"]:
                ids=polys[fi]
                for j in range(1,len(ids)-1): tris.append(V[[ids[0],ids[j],ids[j+1]]])
            if len(tris)>16000:
                tris=[tris[i] for i in np.linspace(0,len(tris)-1,16000,dtype=int)]
            ax.add_collection3d(Poly3DCollection(tris,facecolor="#8da9bf",edgecolor="none",alpha=.95))
            pts=np.asarray(tris).reshape(-1,3); lo=pts.min(axis=0); hi=pts.max(axis=0); center=(lo+hi)/2
            extent=max(float((hi-lo).max()),1e-5)
            ax.set_xlim(center[0]-extent/2,center[0]+extent/2)
            ax.set_ylim(center[1]-extent/2,center[1]+extent/2)
            ax.set_zlim(center[2]-extent/2,center[2]+extent/2)
            ax.view_init(elev=22,azim=-58); ax.set_box_aspect((1,1,1)); ax.set_axis_off()
            ax.set_title(f'{group[-3:]} / component {c["component"]}\n{c["faces"]} faces, area {c["area"]}',fontsize=9)
        fig.suptitle(f"{group}: separate connected surfaces",fontsize=14)
        fig.tight_layout(rect=[0,0,1,.97])
        fig.savefig(OUT/f"{group}-components.jpg",dpi=135)
        plt.close(fig)
payload={"source_obj":obj,"method":"Connected components are defined by shared OBJ vertex indices within each named group. Coincident but duplicated vertices may appear as separate components; semantic identity is not inferred automatically.","axis_note":"OBJ X=length, Y=height, Z=width; original coordinates retained.","groups":all_report}
(OUT/"connected-components.json").write_text(json.dumps(payload,indent=2))
lines=["group | components | largest component faces | largest component size (X,Y,Z)","---|---:|---:|---"]
for g in all_report:
    top=g["components"][0] if g["components"] else {"faces":0,"size":[0,0,0]}
    lines.append(f'{g["group"]} | {g["component_count"]} | {top["faces"]} | {top["size"]}')
(OUT/"connected-components-summary.txt").write_text("\n".join(lines))
print("\n".join(lines))
