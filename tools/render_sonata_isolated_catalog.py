#!/usr/bin/env python3
"""Render every OBJ object separately in top and side views for part identification."""
import zipfile
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

src = Path("source/Hyundai Sonata 2024 (1).zip")
with zipfile.ZipFile(src) as z:
    obj_name = next(n for n in z.namelist() if n.lower().endswith(".obj"))
    verts, groups, cur = [], [], None
    for raw in z.open(obj_name):
        s = raw.decode("utf-8", errors="replace").strip()
        if s.startswith("v "):
            p = s.split()
            verts.append((float(p[1]), float(p[2]), float(p[3])))
        elif s.startswith("o "):
            cur = {"name": s[2:].strip(), "ids": []}
            groups.append(cur)
        elif s.startswith("f ") and cur is not None:
            for c in s.split()[1:]:
                t = c.split("/")[0]
                if t:
                    i = int(t)
                    cur["ids"].append(i-1 if i > 0 else len(verts)+i)

V = np.asarray(verts, dtype=np.float32)
valid = []
for g in groups:
    ids = np.asarray(g["ids"], dtype=np.int64)
    ids = ids[(ids >= 0) & (ids < len(V))]
    if len(ids):
        pts = V[np.unique(ids)]
        valid.append((g["name"], pts))

cols = 6
rows = (len(valid) + cols - 1) // cols
fig, axs = plt.subplots(rows, cols, figsize=(24, rows*3.1), squeeze=False)
for axrow in axs:
    for ax in axrow:
        ax.axis("off")
for idx, (name, pts) in enumerate(valid):
    ax = axs[idx // cols][idx % cols]
    x, y, z = pts[:,0], pts[:,1], pts[:,2]
    # Side profile (X/Y) gives door, hood and trunk panel outlines.
    ax.scatter(x, y, s=0.16, alpha=0.65, rasterized=True)
    ax.set_aspect("equal", adjustable="datalim")
    ax.set_title(name.replace("desirefx_me_", "OBJ "), fontsize=9, pad=2)
    ax.axis("off")
    # Tiny top-view inset helps distinguish left/right and narrow trim pieces.
    ins = ax.inset_axes([0.60, 0.60, 0.38, 0.36])
    ins.scatter(x, z, s=0.12, alpha=0.65, rasterized=True)
    ins.set_aspect("equal", adjustable="datalim")
    ins.axis("off")
    ins.set_facecolor("#f2f2f2")
    ax.margins(0.08)
for idx in range(len(valid), rows*cols):
    axs[idx // cols][idx % cols].axis("off")
fig.suptitle("Hyundai Sonata 2024 — isolated OBJ objects (large: side / inset: top)", fontsize=17)
fig.tight_layout(rect=[0,0,1,0.985])
Path("build").mkdir(exist_ok=True)
fig.savefig("build/sonata-isolated-object-catalog.png", dpi=170)
print(f"Rendered {len(valid)} isolated OBJ objects.")
