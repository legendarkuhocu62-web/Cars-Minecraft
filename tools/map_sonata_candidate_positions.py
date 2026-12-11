#!/usr/bin/env python3
"""Locate roof/window candidate groups individually against the complete Sonata mesh."""
import zipfile
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SRC = Path("source/Hyundai Sonata 2024 (1).zip")
CANDIDATES = {f"desirefx_me_{i:03d}" for i in range(70, 82)}
FOCUS = {
    "desirefx_me_074": ("074 — thin separate panels", "#d62728"),
    "desirefx_me_075": ("075 — window-shaped frames", "#ff8c00"),
    "desirefx_me_077": ("077 — long narrow trim", "#1f77b4"),
}
with zipfile.ZipFile(SRC) as z:
    obj = next(n for n in z.namelist() if n.lower().endswith(".obj"))
    verts, groups, active = [], {}, None
    for raw in z.open(obj):
        s = raw.decode("utf-8", "replace").strip()
        if s.startswith("v "):
            p = s.split()
            verts.append([float(p[1]), float(p[2]), float(p[3])])
        elif s.startswith(("o ", "g ")):
            active = s[2:].strip()
            groups.setdefault(active, [])
        elif s.startswith("f ") and active:
            for tok in s.split()[1:]:
                v = int(tok.split("/")[0])
                groups[active].append(v - 1 if v > 0 else len(verts) + v)

V = np.asarray(verts, dtype=np.float32)
fig, axs = plt.subplots(2, 2, figsize=(19, 13), constrained_layout=True)
views = [(0, 2, "Top view (X / Z)"), (0, 1, "Side view (X / Y)"),
         (2, 1, "Front/rear view (Z / Y)"), (0, 2, "Top close-up (X / Z)")]
for ax, (a, b, title) in zip(axs.flat, views):
    for name, ids in groups.items():
        ids = np.asarray(ids, dtype=np.int64)
        ids = ids[(ids >= 0) & (ids < len(V))]
        if not len(ids):
            continue
        pts = V[np.unique(ids)]
        if len(pts) > 18000:
            pts = pts[np.linspace(0, len(pts)-1, 18000, dtype=int)]
        if name in FOCUS:
            label, color = FOCUS[name]
            ax.scatter(pts[:, a], pts[:, b], s=0.65, c=color, alpha=.98,
                       label=label, rasterized=True)
            mid = pts.mean(axis=0)
            ax.text(mid[a], mid[b], name[-3:], fontsize=10, weight="bold", color=color)
        elif name in CANDIDATES:
            ax.scatter(pts[:, a], pts[:, b], s=.12, c="#777777", alpha=.28, rasterized=True)
        else:
            ax.scatter(pts[:, a], pts[:, b], s=.045, c="#9aa7b4", alpha=.10, rasterized=True)
    ax.set_title(title)
    ax.set_aspect("equal", adjustable="datalim")
    ax.grid(True, alpha=.18)
    ax.set_xlabel(["X", "X", "Z", "X"][views.index((a, b, title))])
    ax.set_ylabel(["Z", "Y", "Y", "Z"][views.index((a, b, title))])
    if title == "Top view (X / Z)":
        ax.legend(loc="best", fontsize=8)
fig.suptitle("Hyundai Sonata — individual positions of groups 074, 075 and 077", fontsize=16)
Path("build").mkdir(exist_ok=True)
fig.savefig("build/sonata-window-parts-individual-map.png", dpi=180)
print("Created individual position map for groups 074, 075 and 077.")
