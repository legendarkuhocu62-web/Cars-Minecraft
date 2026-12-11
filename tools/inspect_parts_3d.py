#!/usr/bin/env python3
"""Render wheel and glazing source groups as actual triangle surfaces."""
import os, zipfile
from collections import defaultdict
import numpy as np

def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    archive="source/Hyundai Sonata 2024 (1).zip"
    out="reports/parts-3d"
    os.makedirs(out,exist_ok=True)
    target={f"desirefx_me_{i:03d}" for i in [28,31,41,45,29,33,43,47,51,53,74,76,62,63]}
    verts=[]; groups=defaultdict(list); group="unnamed"
    with zipfile.ZipFile(archive) as z:
        obj=max((i for i in z.infolist() if i.filename.lower().endswith(".obj")),key=lambda i:i.file_size)
        with z.open(obj) as f:
            for raw in f:
                line=raw.decode("utf-8","replace").strip()
                if line.startswith("v "):
                    p=line.split(); verts.append((float(p[1]),float(p[2]),float(p[3])))
                elif line.startswith(("o ","g ")):
                    group=line[2:].strip() or "unnamed"
                elif line.startswith("f ") and group in target:
                    ids=[]
                    for tok in line.split()[1:]:
                        idx=int(tok.split("/")[0]); ids.append(idx-1 if idx>0 else len(verts)+idx)
                    for j in range(1,len(ids)-1): groups[group].append((ids[0],ids[j],ids[j+1]))
    V=np.asarray(verts,dtype=np.float64)
    views=[("side",0,1),("top",0,2),("front",2,1)]
    for name,tris_idx in sorted(groups.items()):
        if not tris_idx: continue
        tris=np.asarray(tris_idx,dtype=np.int64)
        if len(tris)>18000:
            tris=tris[np.linspace(0,len(tris)-1,18000,dtype=int)]
        P=V[tris]
        fig=plt.figure(figsize=(16,5.5))
        for col,(label,a,b) in enumerate(views,1):
            ax=fig.add_subplot(1,3,col,projection="3d")
            coll=Poly3DCollection(P,facecolor="#aebbc5",edgecolor="#29323a",linewidth=0.035,alpha=1.0)
            ax.add_collection3d(coll)
            lo=P.reshape(-1,3).min(axis=0); hi=P.reshape(-1,3).max(axis=0)
            center=(lo+hi)/2; extent=max(float((hi-lo).max()),1e-5)
            ax.set_xlim(center[0]-extent/2,center[0]+extent/2)
            ax.set_ylim(center[1]-extent/2,center[1]+extent/2)
            ax.set_zlim(center[2]-extent/2,center[2]+extent/2)
            ax.set_box_aspect((1,1,1)); ax.view_init(elev=90 if label=="top" else (0 if label=="side" else 0),azim=-90 if label=="side" else (-90 if label=="top" else 0))
            ax.set_axis_off(); ax.set_title(label.upper(),fontsize=11)
        fig.suptitle(f"{name} — original source triangles ({len(tris_idx):,} triangles)",fontsize=13)
        fig.tight_layout()
        fig.savefig(os.path.join(out,f"{name}.png"),dpi=150)
        plt.close(fig)
    print(f"Rendered {len(groups)} source groups as triangulated surfaces.")
if __name__=="__main__": main()
