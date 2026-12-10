#!/usr/bin/env python3
"""Create orthographic part maps from the untouched Sonata OBJ."""
import zipfile
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

src=Path("source/Hyundai Sonata 2024 (1).zip")
with zipfile.ZipFile(src) as z:
    obj_name=next(n for n in z.namelist() if n.lower().endswith(".obj"))
    verts=[]; groups=[]; cur=None
    for raw in z.open(obj_name):
        s=raw.decode("utf-8",errors="replace").strip()
        if s.startswith("v "):
            p=s.split(); verts.append((float(p[1]),float(p[2]),float(p[3])))
        elif s.startswith("o "):
            cur={"name":s[2:].strip(),"ids":[]}
            groups.append(cur)
        elif s.startswith("f ") and cur is not None:
            for c in s.split()[1:]:
                t=c.split("/")[0]
                if t:
                    i=int(t); cur["ids"].append(i-1 if i>0 else len(verts)+i)
V=np.asarray(verts,dtype=np.float32)
fig,axs=plt.subplots(3,1,figsize=(17,20),constrained_layout=True)
views=[(0,2,"Top view (length X / width Z)"),(0,1,"Side view (length X / height Y)"),(2,1,"Front/rear view (width Z / height Y)")]
for ax,(a,b,title) in zip(axs,views):
    for g in groups:
        ids=np.asarray(g["ids"],dtype=np.int64)
        ids=ids[(ids>=0)&(ids<len(V))]
        if not len(ids): continue
        pts=V[np.unique(ids)]
        # Keep plot light while retaining the silhouette of each separate object.
        if len(pts)>12000: pts=pts[np.linspace(0,len(pts)-1,12000,dtype=int)]
        ax.scatter(pts[:,a],pts[:,b],s=0.12,alpha=0.48,rasterized=True)
        mid=pts.mean(axis=0)
        ax.text(mid[a],mid[b],g["name"].replace("desirefx_me_",""),fontsize=6,alpha=.85)
    ax.set_title(title); ax.set_aspect("equal",adjustable="datalim"); ax.grid(True,alpha=.2)
    ax.set_xlabel(["X","X","Z"][views.index((a,b,title))]); ax.set_ylabel(["Z","Y","Y"][views.index((a,b,title))])
Path("build").mkdir(exist_ok=True)
fig.savefig("build/sonata-object-layout.png",dpi=180)
print("Rendered orthographic maps for",len(groups),"separate OBJ objects.")

# Trigger cloud orthographic render.
