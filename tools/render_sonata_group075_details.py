#!/usr/bin/env python3
"""Render each connected component of Sonata candidate group 075 in orthographic views."""
import zipfile
from pathlib import Path
from collections import defaultdict
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

SRC=Path("source/Hyundai Sonata 2024 (1).zip")
OUT=Path("build/sonata-group075-detail")
OUT.mkdir(parents=True,exist_ok=True)
TARGET="desirefx_me_075"
with zipfile.ZipFile(SRC) as z:
    obj=next(n for n in z.namelist() if n.lower().endswith(".obj"))
    verts=[]; faces=[]; active=None
    for raw in z.open(obj):
        s=raw.decode("utf-8","replace").strip()
        if not s: continue
        if s.startswith("v "):
            p=s.split(); verts.append([float(p[1]),float(p[2]),float(p[3])])
        elif s.startswith(("o ","g ")):
            active=s[2:].strip()
        elif s.startswith("f ") and active==TARGET:
            ids=[]
            for tok in s.split()[1:]:
                v=int(tok.split("/")[0]); ids.append(v-1 if v>0 else len(verts)+v)
            if len(ids)>=3: faces.append(ids)
V=np.asarray(verts,dtype=np.float64)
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
buckets=defaultdict(list)
for i,f in enumerate(faces): buckets[find(f[0])].append(i)
comps=[]
for root,fi in buckets.items():
    ids=sorted({v for i in fi for v in faces[i]})
    pts=V[np.asarray(ids,dtype=np.int64)]
    if len(pts)<8: continue
    lo,hi=pts.min(0),pts.max(0)
    comps.append({"faces":fi,"ids":ids,"pts":pts,"lo":lo,"hi":hi,"center":(lo+hi)/2})
comps.sort(key=lambda c:-len(c["ids"]))
colors=plt.cm.Set1(np.linspace(0,1,max(3,len(comps))))
# Six panels, each showing one component from top, side, and end perspectives.
for start in range(0,len(comps),6):
    batch=comps[start:start+6]
    fig=plt.figure(figsize=(18,10))
    for j,c in enumerate(batch):
        ids=c["ids"]; pts=c["pts"]
        tris=[]
        for fi in c["faces"]:
            f=faces[fi]
            for k in range(1,len(f)-1):
                tris.append(V[[f[0],f[k],f[k+1]]])
        if len(tris)>18000:
            tris=[tris[k] for k in np.linspace(0,len(tris)-1,18000,dtype=int)]
        for vi,(elev,azim,label) in enumerate([(90,-90,"Top"),(0,-90,"Side"),(0,0,"End")]):
            ax=fig.add_subplot(6,3,j*3+vi+1,projection="3d")
            ax.add_collection3d(Poly3DCollection(tris,facecolor=colors[start+j],edgecolor="none",alpha=.95))
            lo,hi=c["lo"],c["hi"]; center=(lo+hi)/2; extent=max(float((hi-lo).max()),1)
            ax.set_xlim(center[0]-extent/2,center[0]+extent/2)
            ax.set_ylim(center[1]-extent/2,center[1]+extent/2)
            ax.set_zlim(center[2]-extent/2,center[2]+extent/2)
            ax.view_init(elev=elev,azim=azim); ax.set_box_aspect((1,1,1)); ax.set_axis_off()
            if vi==0:
                ax.set_title(f"Component {start+j+1} | {len(ids)} vertices\nSize: {(hi-lo).round(0).astype(int).tolist()} mm",fontsize=9)
            else: ax.set_title(label,fontsize=8)
    fig.suptitle("Hyundai Sonata — group 075: isolated connected components (top / side / end)",fontsize=15)
    fig.tight_layout(rect=[0,0,1,.97])
    fig.savefig(OUT/f"group075-components-{start+1}-{start+len(batch)}.jpg",dpi=150)
    plt.close(fig)
print(f"Rendered {len(comps)} components from {TARGET}.")
