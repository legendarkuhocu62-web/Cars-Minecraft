#!/usr/bin/env python3
"""Create isolated per-object thumbnails to identify movable vehicle parts."""
import argparse, zipfile, os, math
from collections import defaultdict

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("archive")
    ap.add_argument("--out",default="reports/parts")
    a=ap.parse_args()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    os.makedirs(a.out,exist_ok=True)
    with zipfile.ZipFile(a.archive) as z:
        obj=max((i for i in z.infolist() if i.filename.lower().endswith(".obj")),key=lambda i:i.file_size)
        verts=[]; groups=defaultdict(list); faces=defaultdict(int); group="unnamed"
        with z.open(obj) as f:
            for raw in f:
                s=raw.decode("utf-8","replace").strip()
                if s.startswith("v "):
                    p=s.split()
                    try: verts.append((float(p[1]),float(p[2]),float(p[3])))
                    except (ValueError,IndexError): pass
                elif s.startswith(("o ","g ")): group=s[2:].strip() or "unnamed"
                elif s.startswith("f "):
                    faces[group]+=1
                    for t in s.split()[1:]:
                        try: i=int(t.split("/",1)[0])
                        except ValueError: continue
                        i=i-1 if i>0 else len(verts)+i
                        if 0<=i<len(verts): groups[group].append(i)
        v=np.asarray(verts,dtype=np.float32)
        names=sorted(groups)
        for page in range((len(names)+15)//16):
            subset=names[page*16:(page+1)*16]
            fig,axs=plt.subplots(4,4,figsize=(16,12),dpi=140)
            for ax,name in zip(axs.flat,subset):
                ids=np.unique(np.asarray(groups[name],dtype=np.int64))
                if len(ids)>2200: ids=ids[np.linspace(0,len(ids)-1,2200,dtype=np.int64)]
                p=v[ids]
                ax.scatter(p[:,0],p[:,1],s=.18,alpha=.7)
                ax.set_title(f"{name}\n{faces[name]:,} faces | {len(ids):,} sampled verts",fontsize=8)
                ax.set_aspect("equal",adjustable="datalim")
                ax.tick_params(labelsize=5)
                ax.grid(True,linewidth=.2,alpha=.2)
            for ax in list(axs.flat)[len(subset):]: ax.axis("off")
            fig.suptitle(f"Hyundai Sonata 2024 — isolated object side-view sheet {page+1}",fontsize=13)
            fig.tight_layout()
            fig.savefig(os.path.join(a.out,f"parts-{page+1:02d}.png"),bbox_inches="tight")
            plt.close(fig)
        print(f"Rendered {len(names)} isolated objects across {(len(names)+15)//16} sheets")
if __name__=="__main__": main()
