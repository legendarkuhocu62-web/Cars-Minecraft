#!/usr/bin/env python3
"""Map each named OBJ object to its spatial bounds; source archive is read-only."""
import csv, json, zipfile
from pathlib import Path
import numpy as np

src=Path("source/Hyundai Sonata 2024 (1).zip")
with zipfile.ZipFile(src) as z:
    obj_name=next(n for n in z.namelist() if n.lower().endswith(".obj"))
    vertices=[]
    objects=[]
    current=None
    for raw in z.open(obj_name):
        s=raw.decode("utf-8",errors="replace").strip()
        if s.startswith("v "):
            p=s.split()
            vertices.append((float(p[1]),float(p[2]),float(p[3])))
        elif s.startswith("o "):
            current={"name":s[2:].strip(),"indices":[],"faces":0}
            objects.append(current)
        elif s.startswith("f ") and current is not None:
            current["faces"]+=1
            for corner in s.split()[1:]:
                token=corner.split("/")[0]
                if token:
                    idx=int(token)
                    current["indices"].append(idx-1 if idx>0 else len(vertices)+idx)
verts=np.asarray(vertices,dtype=np.float32)
rows=[]
for o in objects:
    ids=np.asarray(o["indices"],dtype=np.int64)
    ids=ids[(ids>=0)&(ids<len(verts))]
    if len(ids):
        pts=verts[np.unique(ids)]
        lo=pts.min(axis=0); hi=pts.max(axis=0); center=(lo+hi)/2
        rows.append({"object":o["name"],"faces":o["faces"],
          "min_x":float(lo[0]),"min_y":float(lo[1]),"min_z":float(lo[2]),
          "max_x":float(hi[0]),"max_y":float(hi[1]),"max_z":float(hi[2]),
          "size_x":float(hi[0]-lo[0]),"size_y":float(hi[1]-lo[1]),"size_z":float(hi[2]-lo[2]),
          "center_x":float(center[0]),"center_y":float(center[1]),"center_z":float(center[2])})
Path("build").mkdir(exist_ok=True)
with open("build/sonata-object-bounds.csv","w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
Path("build/sonata-object-bounds.json").write_text(json.dumps(rows,indent=2))
print("Objects mapped:",len(rows))
for r in sorted(rows,key=lambda x:x["faces"],reverse=True)[:20]:
    print(r["object"],"faces",r["faces"],"size",tuple(round(r[k],1) for k in ("size_x","size_y","size_z")),"center",tuple(round(r[k],1) for k in ("center_x","center_y","center_z")))

# Trigger cloud mapping workflow.

# Re-run bounds mapping to identify the real glass surface objects.
