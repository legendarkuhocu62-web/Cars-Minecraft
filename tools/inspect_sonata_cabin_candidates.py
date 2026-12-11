#!/usr/bin/env python3
"""Inspect likely cabin/interior OBJ objects without changing the source archive."""
import zipfile
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

src = Path("source/Hyundai Sonata 2024 (1).zip")
with zipfile.ZipFile(src) as z:
    obj_name = next(n for n in z.namelist() if n.lower().endswith(".obj"))
    verts, groups, cur = [], [], None
    for raw in z.open(obj_name):
        s = raw.decode("utf-8", errors="replace").strip()
        if s.startswith("v "):
            p=s.split(); verts.append((float(p[1]),float(p[2]),float(p[3])))
        elif s.startswith("o "):
            cur={"name":s[2:].strip(),"ids":[]}; groups.append(cur)
        elif s.startswith("f ") and cur is not None:
            for c in s.split()[1:]:
                t=c.split("/")[0]
                if t:
                    i=int(t); cur["ids"].append(i-1 if i>0 else len(verts)+i)
V=np.asarray(verts,dtype=np.float32)
# Cabin envelope estimated from the complete car bounds; keep all candidate objects
# that have a meaningful amount of geometry inside the passenger-compartment region.
candidates=[]
for g in groups:
    ids=np.asarray(g["ids"],dtype=np.int64)
    ids=ids[(ids>=0)&(ids<len(V))]
    if not len(ids): continue
    pts=V[np.unique(ids)]
    x,y,z=pts[:,0],pts[:,1],pts[:,2]
    # Passenger cabin is central longitudinally, above the floor, within body width.
    mask=(x>-3900)&(x<-650)&(y>350)&(y<1900)&(z>700)&(z<3000)
    ratio=float(mask.mean())
    if ratio>0.12 and len(pts)>120:
        candidates.append((g["name"],pts,ratio))
candidates.sort(key=lambda q:q[2],reverse=True)
if not candidates:
    raise RuntimeError("No cabin-region candidate objects found; inspect coordinate envelope.")
n=len(candidates); cols=3; rows=(n+cols-1)//cols
fig=plt.figure(figsize=(18,rows*5.2))
for i,(name,pts,ratio) in enumerate(candidates):
    ax=fig.add_subplot(rows,cols,i+1,projection="3d")
    # Render a deterministic subset for a legible diagnostic view.
    if len(pts)>18000:
        ids=np.linspace(0,len(pts)-1,18000,dtype=int); p=pts[ids]
    else: p=pts
    ax.scatter(p[:,0],p[:,2],p[:,1],s=0.18,alpha=0.45)
    ax.set_xlabel("Length X"); ax.set_ylabel("Width Z"); ax.set_zlabel("Height Y")
    ax.set_title(f"{name}\n{len(pts):,} vertices | cabin overlap {ratio:.0%}",fontsize=10)
    ax.view_init(elev=22,azim=-58)
    ax.set_box_aspect((4.8,2.1,1.5))
fig.suptitle("Hyundai Sonata 2024 — objects overlapping estimated passenger cabin\nDiagnostic only: overlap does not prove semantic part identity",fontsize=15)
fig.tight_layout(rect=[0,0,1,0.96])
Path("build").mkdir(exist_ok=True)
fig.savefig("build/sonata-cabin-candidates.png",dpi=150)
with open("build/sonata-cabin-candidates.txt","w") as f:
    for name,pts,ratio in candidates:
        lo=pts.min(axis=0); hi=pts.max(axis=0)
        f.write(f"{name}: vertices={len(pts)} cabin_overlap={ratio:.3f} bounds={lo.tolist()}..{hi.tolist()}\n")
print(f"Rendered {len(candidates)} cabin-region candidate objects.")
