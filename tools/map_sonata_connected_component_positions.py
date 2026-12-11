#!/usr/bin/env python3
"""Map connected candidate window components against the complete Hyundai Sonata OBJ."""
import zipfile, json
from pathlib import Path
from collections import defaultdict
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SRC=Path("source/Hyundai Sonata 2024 (1).zip")
OUT=Path("build/sonata-component-position-map")
OUT.mkdir(parents=True,exist_ok=True)
TARGET={f"desirefx_me_{i:03d}" for i in range(73,82)}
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
# Faint complete-car context, sampled from all original faces.
all_ids=[]
for faces in groups.values():
    for face in faces:
        all_ids.extend(face)
all_ids=np.asarray(all_ids,dtype=np.int64)
all_ids=all_ids[(all_ids>=0)&(all_ids<len(V))]
context=V[np.unique(all_ids)]
if len(context)>160000:
    context=context[np.linspace(0,len(context)-1,160000,dtype=int)]
fig,axs=plt.subplots(2,2,figsize=(20,15),constrained_layout=True)
views=[(0,2,"Top: length / width"),(0,1,"Side: length / height"),(2,1,"End: width / height"),(0,2,"Top close-up")]
palette=plt.cm.tab20(np.linspace(0,1,20))
legend=[]
for ax,(a,b,title) in zip(axs.flat,views):
    ax.scatter(context[:,a],context[:,b],s=.10,c="#aeb7c1",alpha=.16,rasterized=True)
    for gi,gname in enumerate(sorted(TARGET)):
        faces=groups.get(gname,[])
        if not faces: continue
        parent={}
        def find(x):
            parent.setdefault(x,x)
            if parent[x]!=x: parent[x]=find(parent[x])
            return parent[x]
        def union(a,b):
            ra,rb=find(a),find(b)
            if ra!=rb: parent[rb]=ra
        for face in faces:
            for v in face: find(v)
            for v in face[1:]: union(face[0],v)
        buckets=defaultdict(set)
        for fi,face in enumerate(faces):
            buckets[find(face[0])].update(face)
        comps=[]
        for root,ids in buckets.items():
            pts=V[np.asarray(sorted(ids),dtype=np.int64)]
            if len(pts)<8: continue
            comps.append((len(ids),pts))
        comps.sort(key=lambda x:-x[0])
        for ci,(n,pts) in enumerate(comps[:12],1):
            # Keep large candidate components visually distinct, smaller ones lightly visible.
            color=palette[(gi*3+ci-1)%20]
            alpha=.9 if n>100 else .55
            ax.scatter(pts[:,a],pts[:,b],s=1.0 if n>100 else .55,c=[color],alpha=alpha,rasterized=True)
            mid=pts.mean(axis=0)
            if title!="Top close-up" or n>100:
                ax.annotate(f"{gname[-3:]}:{ci}",(mid[a],mid[b]),fontsize=6,color=color[:3],weight="bold")
            if title=="Top: length / width":
                legend.append(plt.Line2D([0],[0],marker='o',color='w',markerfacecolor=color,label=f"{gname[-3:]} comp {ci} ({n}v)",markersize=5))
    ax.set_title(title); ax.set_aspect("equal",adjustable="datalim"); ax.grid(True,alpha=.16)
    ax.set_xlabel(["X (length)","X (length)","Z (width)","X (length)"][views.index((a,b,title))])
    ax.set_ylabel(["Z (width)","Y (height)","Y (height)","Z (width)"][views.index((a,b,title))])
fig.suptitle("Hyundai Sonata — connected candidate components positioned on the complete source model",fontsize=15)
if legend: fig.legend(handles=legend[:24],loc="outside lower center",ncol=6,fontsize=7)
fig.savefig(OUT/"sonata-connected-components-position-map.png",dpi=180)
# Compact center/bounds report for semantic inspection.
rows=[]
for gname in sorted(TARGET):
    faces=groups.get(gname,[])
    if not faces: continue
    parent={}
    def find(x):
        parent.setdefault(x,x)
        if parent[x]!=x: parent[x]=find(parent[x])
        return parent[x]
    def union(a,b):
        ra,rb=find(a),find(b)
        if ra!=rb: parent[rb]=ra
    for face in faces:
        for v in face: find(v)
        for v in face[1:]: union(face[0],v)
    buckets=defaultdict(set)
    for face in faces: buckets[find(face[0])].update(face)
    comps=[]
    for ids in buckets.values():
        pts=V[np.asarray(sorted(ids),dtype=np.int64)]
        if len(pts)<8: continue
        lo,hi=pts.min(0),pts.max(0); center=(lo+hi)/2
        comps.append({"vertices":len(pts),"center":center.round(2).tolist(),"min":lo.round(2).tolist(),"max":hi.round(2).tolist(),"size":(hi-lo).round(2).tolist()})
    comps.sort(key=lambda x:-x["vertices"])
    rows.append({"group":gname,"components":comps[:20]})
(OUT/"component-position-report.json").write_text(json.dumps(rows,indent=2))
print(f"Created position map and report for {len(rows)} groups.")
