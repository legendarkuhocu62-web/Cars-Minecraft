#!/usr/bin/env python3
"""Render isolated OBJ groups in side, top and front orthographic projections."""
import argparse, os, zipfile
from collections import defaultdict

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archive")
    ap.add_argument("--out", default="reports/parts-3d")
    a = ap.parse_args()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    verts, groups, faces = [], defaultdict(list), defaultdict(int)
    group = "unnamed"
    with zipfile.ZipFile(a.archive) as z:
        obj = max((i for i in z.infolist() if i.filename.lower().endswith(".obj")), key=lambda i:i.file_size)
        with z.open(obj) as f:
            for raw in f:
                s = raw.decode("utf-8", "replace").strip()
                if s.startswith("v "):
                    p = s.split()
                    try: verts.append((float(p[1]), float(p[2]), float(p[3])))
                    except (ValueError, IndexError): pass
                elif s.startswith(("o ", "g ")):
                    group = s[2:].strip() or "unnamed"
                elif s.startswith("f "):
                    faces[group] += 1
                    for token in s.split()[1:]:
                        try: idx = int(token.split("/", 1)[0])
                        except ValueError: continue
                        idx = idx - 1 if idx > 0 else len(verts) + idx
                        if 0 <= idx < len(verts): groups[group].append(idx)

    v = np.asarray(verts, dtype=np.float32)
    os.makedirs(a.out, exist_ok=True)
    names = sorted(groups)
    views = [("SIDE  (length × height)", 0, 1), ("TOP  (length × width)", 0, 2), ("FRONT  (width × height)", 2, 1)]
    # Four objects per page keeps small details legible.
    for page in range((len(names) + 3) // 4):
        subset = names[page*4:(page+1)*4]
        fig, axs = plt.subplots(len(subset), 3, figsize=(18, 4.2*len(subset)), squeeze=False, dpi=130)
        for row, name in enumerate(subset):
            ids = np.unique(np.asarray(groups[name], dtype=np.int64))
            if len(ids) > 18000:
                ids = ids[np.linspace(0, len(ids)-1, 18000, dtype=np.int64)]
            p = v[ids]
            for col, (label, x, y) in enumerate(views):
                ax = axs[row, col]
                ax.scatter(p[:, x], p[:, y], s=0.12 if len(ids)>5000 else 0.35, alpha=0.65)
                ax.set_aspect("equal", adjustable="datalim")
                ax.grid(True, linewidth=0.25, alpha=0.25)
                ax.set_title(label, fontsize=9)
                ax.tick_params(labelsize=6)
                if row == 0: ax.set_xlabel("")
            axs[row, 0].set_ylabel(f"{name}\n{faces[name]:,} faces", fontsize=9)
        fig.suptitle(f"Hyundai Sonata 2024 — isolated mesh groups {page*4+1}–{page*4+len(subset)}", fontsize=14)
        fig.tight_layout(rect=(0, 0, 1, 0.97))
        fig.savefig(os.path.join(a.out, f"parts-3d-{page+1:02d}.png"), bbox_inches="tight")
        plt.close(fig)
    print(f"Rendered {len(names)} mesh groups in {len(names)*3} orthographic views.")

if __name__ == "__main__":
    main()
