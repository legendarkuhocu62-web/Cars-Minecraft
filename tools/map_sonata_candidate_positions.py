#!/usr/bin/env python3
"""Plot candidate roof/glass objects in their original positions relative to the body."""
import zipfile
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
SRC=Path("source/Hyundai Sonata 2024 (1).zip")
CAND={f"desirefx_me_{i:03d}" for i in range(70,82)}
with zipfile.ZipFile(SRC) as z:
    obj=next(n for n in z.namelist() if n.lower().endswith(".obj"))
    verts=[]; groups={}; active=None
    for raw in z.open(obj):
        s=raw.decode("utf-8","replace").strip()
        if s.startswith("v "):
            p=s.split(); verts.append([float(p[1]),float(p[2]),float(p[3])])
        elif s.startswith(("o ","g ")):
            active=s[2:].strip(); groups.setdefault(active,[])
        elif s.startswith("f ") and active:
            for tok in s.split()[1:]:
                v=int(tok.split("/")[0]); groups[active].append(v-1 if v>0 else len(verts)+v)
V=np.asarray(verts,dtype=np.float32)
fig,axs=plt.subplots(2,2,figsize=(18,12),constrained_layout=True)
views=[(0,2,"Top: X / Z"),(0,1,"Side: X / Y"),(2,1,"Front: Z / Y"),(0,2,"Top close-up: candidates")]
for ax,(a,b,title) in zip(axs.flat,views):
    for name,ids in groups.items():
        ids=np.asarray(ids,dtype=np.int64); ids=ids[(ids>=0)&(ids<len(V))]
        if not len(ids): continue
        pts=V[np.unique(ids)]
        if len(pts)>18000: pts=pts[np.linspace(0,len(pts)-1,18000,dtype=int)]
        cand=name in CAND
        ax.scatter(pts[:,a],pts[:,b],s=0.16 if cand else 0.045,
                   c="#e24a33" if cand else "#9aa7b4",
                   alpha=.9 if cand else .13,rasterized=True)
        if cand:
            mid=pts.mean(axis=0)
            ax.text(mid[a],mid[b],name[-3:],fontsize=8,color="#b3261e")
    ax.set_title(title); ax.set_aspect("equal",adjustable="datalim"); ax.grid(True,alpha=.18)
    ax.set_xlabel(["X","X","Z","X"][views.index((a,b,title))])
    ax.set_ylabel(["Z","Y","Y","Z"][views.index((a,b,title))])
fig.suptitle("Sonata source geometry — groups 070–081 highlighted in red",fontsize=16)
Path("build").mkdir(exist_ok=True)
fig.savefig("build/sonata-candidate-groups-position-map.png",dpi=180)
print("Created original-coordinate spatial map for groups 070–081.")
