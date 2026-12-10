#!/usr/bin/env python3
"""Render orthographic point-cloud views of OBJ groups for manual part identification."""
import argparse, zipfile, math, os
from collections import defaultdict

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("archive")
    ap.add_argument("--out", default="reports/visual")
    a=ap.parse_args()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    os.makedirs(a.out, exist_ok=True)
    with zipfile.ZipFile(a.archive) as z:
        info=max((i for i in z.infolist() if i.filename.lower().endswith(".obj")),key=lambda i:i.file_size)
        verts=[]
        by_group=defaultdict(list)
        group="(default)"
        with z.open(info) as f:
            for raw in f:
                line=raw.decode("utf-8","replace").strip()
                if line.startswith("v "):
                    p=line.split()
                    try: verts.append((float(p[1]),float(p[2]),float(p[3])))
                    except (ValueError,IndexError): pass
                elif line.startswith(("o ","g ")):
                    group=line[2:].strip() or "(unnamed)"
                elif line.startswith("f "):
                    for token in line.split()[1:]:
                        try: idx=int(token.split("/",1)[0])
                        except ValueError: continue
                        idx=idx-1 if idx>0 else len(verts)+idx
                        if 0<=idx<len(verts): by_group[group].append(idx)
        pts=np.asarray(verts,dtype=np.float32)
        fig,axes=plt.subplots(1,3,figsize=(18,7),dpi=160)
        titles=["TOP VIEW  (length × width)","SIDE VIEW  (length × height)","FRONT VIEW  (width × height)"]
        # Plot each group in a distinct palette color; deterministic sampling keeps the image legible.
        cmap=plt.get_cmap("turbo")
        names=sorted(by_group)
        for gi,name in enumerate(names):
            ids=np.asarray(by_group[name],dtype=np.int64)
            if len(ids)>2200:
                ids=ids[np.linspace(0,len(ids)-1,2200,dtype=np.int64)]
            q=pts[ids]
            c=cmap(gi/max(1,len(names)-1))
            axes[0].scatter(q[:,0],q[:,2],s=.12,color=c,alpha=.72,rasterized=True)
            axes[1].scatter(q[:,0],q[:,1],s=.12,color=c,alpha=.72,rasterized=True)
            axes[2].scatter(q[:,2],q[:,1],s=.12,color=c,alpha=.72,rasterized=True)
        for ax,title in zip(axes,titles):
            ax.set_title(title,fontsize=11)
            ax.set_aspect("equal",adjustable="box")
            ax.grid(True,linewidth=.25,alpha=.25)
            ax.tick_params(labelsize=7)
        axes[0].set_xlabel("X"); axes[0].set_ylabel("Z")
        axes[1].set_xlabel("X"); axes[1].set_ylabel("Y")
        axes[2].set_xlabel("Z"); axes[2].set_ylabel("Y")
        fig.suptitle("Hyundai Sonata 2024 — original OBJ geometry overview (group colors)",fontsize=14)
        fig.tight_layout()
        fig.savefig(os.path.join(a.out,"sonata-orthographic-overview.png"),bbox_inches="tight")
        plt.close(fig)
        print(f"Rendered orthographic overview from {len(names)} groups and {len(verts):,} vertices")

if __name__=="__main__": main()
