#!/usr/bin/env python3
"""Overlay each group-075 connected component on full Sonata in true orthographic projections."""
import zipfile
from pathlib import Path
from collections import defaultdict
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SRC=Path("source/Hyundai Sonata 2024 (1).zip")
OUT=Path("build/sonata-group075-position")
OUT.mkdir(parents=True,exist_ok=True)
TARGET="desirefx_me_075"
with zipfile.ZipFile(SRC) as z:
    obj=next(n for n in z.namelist() if n.lower().endswith(".obj"))
    verts=[]; groups={}; active=None
    for raw in z.open(obj):
        s=raw.decode("utf-8","replace").strip()
        if not s: continue
        if s.startswith("v "):
            p=s.split(); verts.append([float(p[1]),float(p[2]),float(p[3])])
        elif s.startswith(("o ","g ")):
            active=s[2:].strip()
            groups.setdefault(active,[])
        elif s.startswith("f ") and active:
            ids=[]
            for tok in s.split()[1:]:
                v=int(tok.split("/")[0]); ids.append(v-1 if v>0 else len(verts)+v)
            if len(ids)>=3: groups[active].append(ids)
V=np.asarray(verts,dtype=np.float32)
# Rebuild six vertex-connected components in group 075.
faces=groups.get(TARGET,[])
parent={}
def find(x):
    parent.setdefault(x,x)
    if parent[x]!=x: parent[x]=find(parent[x])
    return parent[x]
def union(a,b):
    ra,rb=find(a),find(b)
    if ra!=rb: parent[rb]=ra
for f in faces:
    for v in f: find(v)
    for v in f[1:]: union(f[0],v)
buckets=defaultdict(set)
for f in faces: buckets[find(f[0])].update(f)
comps=[]
for ids in buckets.values():
    ids=np.asarray(sorted(ids),dtype=np.int64)
    if len(ids)<8: continue
    pts=V[ids]
    comps.append({"ids":ids,"pts":pts,"center":pts.mean(0),"size":pts.max(0)-pts.min(0)})
comps.sort(key=lambda c:-len(c["ids"]))
# Context from all source groups, sampled to keep the figure compact.
all_ids=[]
for fs in groups.values():
    for f in fs: all_ids.extend(f)
all_ids=np.asarray(all_ids,dtype=np.int64)
all_ids=all_ids[(all_ids>=0)&(all_ids<len(V))]
ctx=V[np.unique(all_ids)]
if len(ctx)>180000: ctx=ctx[np.linspace(0,len(ctx)-1,180000,dtype=int)]
colors=plt.cm.tab10(np.arange(max(10,len(comps))))
fig,axs=plt.subplots(1,3,figsize=(22,9))
projections=[(0,2,"Top view (X length / Z width)"),(0,1,"Side view (X length / Y height)"),(2,1,"End view (Z width / Y height)")]
for ax,(a,b,title) in zip(axs,projections):
    ax.scatter(ctx[:,a],ctx[:,b],s=.12,c="#9aa5b1",alpha=.12,rasterized=True)
    for i,c in enumerate(comps):
        p=c["pts"]
        ax.scatter(p[:,a],p[:,b],s=1.2,c=[colors[i]],alpha=.95,rasterized=True,label=f"Component {i+1} ({len(c['ids'])} vertices)")
        m=c["center"]
        ax.annotate(str(i+1),(m[a],m[b]),fontsize=10,weight="bold",color=colors[i],bbox={"boxstyle":"round,pad=.2","fc":"white","ec":colors[i],"alpha":.9})
    ax.set_title(title); ax.set_aspect("equal",adjustable="datalim"); ax.grid(True,alpha=.18)
    ax.set_xlabel(["X (length)","X (length)","Z (width)"][projections.index((a,b,title))])
    ax.set_ylabel(["Z (width)","Y (height)","Y (height)"][projections.index((a,b,title))])
axs[0].legend(loc="best",fontsize=8)
fig.suptitle("Hyundai Sonata — group 075 components overlaid on complete model",fontsize=16)
fig.tight_layout(rect=[0,0,1,.95])
fig.savefig(OUT/"group075-components-on-full-car.png",dpi=180)
with (OUT/"group075-component-centers.txt").open("w") as f:
    f.write("component | vertices | center X,Y,Z | size X,Y,Z\n")
    for i,c in enumerate(comps,1):
        f.write(f"{i} | {len(c['ids'])} | {c['center'].round(1).tolist()} | {c['size'].round(1).tolist()}\n")
print(f"Rendered {len(comps)} components on full-car context.")
