#!/usr/bin/env python3
"""Render every source OBJ group as an isolated diagnostic thumbnail."""
import zipfile, math
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

SRC=Path("source/Hyundai Sonata 2024 (1).zip")
OUT=Path("build/sonata-group-diagnostics")
OUT.mkdir(parents=True,exist_ok=True)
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
            face=[]
            for tok in s.split()[1:]:
                v=int(tok.split("/")[0]); face.append(v-1 if v>0 else len(verts)+v)
            if len(face)>=3:
                for i in range(1,len(face)-1): groups[active].append((face[0],face[i],face[i+1]))
V=np.asarray(verts,dtype=np.float32)
names=[n for n,f in groups.items() if f]
cols=4; rows=math.ceil(len(names)/cols)
fig=plt.figure(figsize=(18,rows*3.1))
for k,name in enumerate(names):
    ax=fig.add_subplot(rows,cols,k+1,projection="3d")
    tri=np.asarray(groups[name],dtype=np.int64)
    # Keep diagnostic rendering responsive while preserving broad shape.
    if len(tri)>18000: tri=tri[np.linspace(0,len(tri)-1,18000,dtype=int)]
    pts=V[tri]
    flat=pts.reshape(-1,3)
    lo=flat.min(axis=0); hi=flat.max(axis=0); center=(lo+hi)/2
    extent=max(float((hi-lo).max()),1e-5)
    poly=Poly3DCollection(pts,facecolor="#9aa7b4",edgecolor="none",alpha=1.0)
    ax.add_collection3d(poly)
    ax.set_xlim(center[0]-extent/2,center[0]+extent/2)
    ax.set_ylim(center[1]-extent/2,center[1]+extent/2)
    ax.set_zlim(center[2]-extent/2,center[2]+extent/2)
    ax.view_init(elev=22,azim=-58)
    ax.set_box_aspect((1,1,1)); ax.set_axis_off()
    ax.set_title(name.replace("desirefx_me_","Group "),fontsize=9,pad=1)
fig.suptitle("Hyundai Sonata — isolated source OBJ groups (all 76)",fontsize=16)
fig.tight_layout(rect=[0,0,1,.985])
fig.savefig(OUT/"all-groups-contact-sheet.jpg",dpi=140)
plt.close(fig)
# Also render focused groups suspected to contain exterior glazing/roof.
focus=["desirefx_me_027","desirefx_me_054","desirefx_me_058","desirefx_me_059","desirefx_me_062","desirefx_me_065","desirefx_me_070","desirefx_me_071","desirefx_me_072","desirefx_me_073","desirefx_me_074","desirefx_me_075","desirefx_me_076","desirefx_me_077","desirefx_me_078","desirefx_me_079","desirefx_me_080","desirefx_me_081"]
for name in focus:
    if name not in groups or not groups[name]: continue
    tri=np.asarray(groups[name],dtype=np.int64)
    if len(tri)>90000: tri=tri[np.linspace(0,len(tri)-1,90000,dtype=int)]
    pts=V[tri]; flat=pts.reshape(-1,3); lo=flat.min(axis=0); hi=flat.max(axis=0); center=(lo+hi)/2; extent=max(float((hi-lo).max()),1e-5)
    fig=plt.figure(figsize=(10,8)); ax=fig.add_subplot(111,projection="3d")
    ax.add_collection3d(Poly3DCollection(pts,facecolor="#9aa7b4",edgecolor="none"))
    ax.set_xlim(center[0]-extent/2,center[0]+extent/2); ax.set_ylim(center[1]-extent/2,center[1]+extent/2); ax.set_zlim(center[2]-extent/2,center[2]+extent/2)
    ax.view_init(elev=22,azim=-58); ax.set_box_aspect((1,1,1)); ax.set_axis_off()
    ax.set_title(name); fig.tight_layout(); fig.savefig(OUT/(name+".jpg"),dpi=150); plt.close(fig)
print("Rendered",len(names),"OBJ groups")
