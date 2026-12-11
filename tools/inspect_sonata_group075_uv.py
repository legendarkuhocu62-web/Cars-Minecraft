#!/usr/bin/env python3
"""Inspect UV islands and source texture candidates for each connected group-075 component."""
import io, json, zipfile
from pathlib import Path
from collections import defaultdict
import numpy as np
from PIL import Image, ImageDraw
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SRC=Path("source/Hyundai Sonata 2024 (1).zip")
OUT=Path("build/sonata-group075-uv")
OUT.mkdir(parents=True,exist_ok=True)
TARGET="desirefx_me_075"
with zipfile.ZipFile(SRC) as z:
    names=z.namelist()
    objname=next(n for n in names if n.lower().endswith(".obj"))
    verts=[]; uvs=[]; faces=[]; face_samples=[]; group_uv=defaultdict(lambda: {"faces":0,"corners":0,"uv_indices":set(),"materials":set()}); active=None; material="(none)"
    mtl_text=[]
    for n in names:
        if n.lower().endswith(".mtl"):
            mtl_text.append(z.read(n).decode("utf-8","replace"))
    for raw in z.open(objname):
        s=raw.decode("utf-8","replace").strip()
        if not s or s.startswith("#"): continue
        if s.startswith("v "):
            p=s.split(); verts.append([float(p[1]),float(p[2]),float(p[3])])
        elif s.startswith("vt "):
            p=s.split(); uvs.append([float(p[1]),float(p[2])])
        elif s.startswith(("o ","g ")):
            active=s[2:].strip()
        elif s.startswith("usemtl "):
            material=s[7:].strip()
        elif s.startswith("f "):
            tokens=s.split()[1:]
            group_uv[active]["faces"]+=1
            group_uv[active]["corners"]+=len(tokens)
            group_uv[active]["materials"].add(material)
            for tok in tokens:
                b=tok.split("/")
                if len(b)>1 and b[1]: group_uv[active]["uv_indices"].add(int(b[1]))
            if active!=TARGET: continue
            if len(face_samples)<30: face_samples.append({"active_group":active,"raw":s[:1200]})
            corners=[]
            for tok in s.split()[1:]:
                b=tok.split("/")
                vi=int(b[0]); vi=vi-1 if vi>0 else len(verts)+vi
                ti=None
                if len(b)>1 and b[1]:
                    ti=int(b[1]); ti=ti-1 if ti>0 else len(uvs)+ti
                corners.append((vi,ti,material))
            if len(corners)>=3: faces.append(corners)
texture_exts=(".png",".jpg",".jpeg",".tga",".bmp")
with zipfile.ZipFile(SRC) as texture_zip:
    texture_data={n:texture_zip.read(n) for n in names if n.lower().endswith(texture_exts)}
V=np.asarray(verts,dtype=np.float32); UV=np.asarray(uvs,dtype=np.float32)
group_audit=[{"group":g,"faces":v["faces"],"corners":v["corners"],"unique_uv_indices":len(v["uv_indices"]),"uv_index_min":min(v["uv_indices"]) if v["uv_indices"] else None,"uv_index_max":max(v["uv_indices"]) if v["uv_indices"] else None,"materials":sorted(v["materials"])} for g,v in sorted(group_uv.items())]
(OUT/"all-groups-uv-audit.json").write_text(json.dumps(group_audit,indent=2),encoding="utf-8")
# Audit the actual texture-coordinate indices referenced by group 075.
referenced_ti=[corner[1] for face in faces for corner in face if corner[1] is not None]
unique_ti=sorted(set(referenced_ti))
uv_audit={"group_face_corners":sum(len(face) for face in faces),"corners_with_uv_index":len(referenced_ti),"unique_uv_indices":len(unique_ti),"uv_index_min":min(unique_ti) if unique_ti else None,"uv_index_max":max(unique_ti) if unique_ti else None,"sample_indices_and_values":[{"index":i,"uv":UV[i].tolist()} for i in unique_ti[:40]],"first_uv_coordinates":UV[:20].tolist(),"sample_face_lines":face_samples}
(OUT/"group075-uv-index-audit.json").write_text(json.dumps(uv_audit,indent=2),encoding="utf-8")
# Rebuild geometry-connected components and retain each face's UV corners.
parent={}
def find(x):
    parent.setdefault(x,x)
    if parent[x]!=x: parent[x]=find(parent[x])
    return parent[x]
def union(a,b):
    ra,rb=find(a),find(b)
    if ra!=rb: parent[rb]=ra
for f in faces:
    for vi,_,_ in f: find(vi)
    for vi,_,_ in f[1:]: union(f[0][0],vi)
buckets=defaultdict(list)
for f in faces: buckets[find(f[0][0])].append(f)
components=[]
for root,fs in buckets.items():
    ids={c[0] for f in fs for c in f}
    if len(ids)>=8: components.append((fs,ids))
components.sort(key=lambda x:-len(x[1]))
fig,axs=plt.subplots(2,3,figsize=(18,11))
report=[]
for i,(fs,ids) in enumerate(components[:6]):
    ax=axs.flat[i]
    uvtri=[]; missing=0; used=[]
    for f in fs:
        for j in range(1,len(f)-1):
            tri=[f[0],f[j],f[j+1]]
            if all(c[1] is not None and 0<=c[1]<len(UV) for c in tri):
                uvtri.append(UV[[c[1] for c in tri]])
                used.extend(c[1] for c in tri)
            else: missing+=len(tri)
    if uvtri:
        arr=np.asarray(uvtri)
        # Plot UV triangles with their real island boundaries; do not connect unrelated islands.
        for tri in arr[::max(1,len(arr)//25000)]:
            closed=np.vstack([tri,tri[0]])
            ax.plot(closed[:,0],closed[:,1],color="#1565c0",linewidth=.22,alpha=.32)
        ax.scatter(UV[np.unique(used),0],UV[np.unique(used),1],s=.08,c="#ef6c00",alpha=.22)
        uvmin=UV[np.unique(used)].min(0).tolist(); uvmax=UV[np.unique(used)].max(0).tolist()
        coverage=len(used)/(sum(len(f) for f in fs))
    else:
        uvmin=uvmax=[None,None]; coverage=0
    ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal")
    ax.set_title(f"Component {i+1}: {len(ids)} vertices, {len(fs)} faces")
    ax.set_xlabel("U"); ax.set_ylabel("V"); ax.grid(alpha=.22)
    report.append({"component":i+1,"vertices":len(ids),"faces":len(fs),"uv_corner_coverage":round(coverage,5),"uv_min":uvmin,"uv_max":uvmax,"missing_uv_corners":missing,"materials":dict(__import__('collections').Counter(c[2] for f in fs for c in f))})
fig.suptitle("Sonata group 075 — UV islands by connected component (0–1 UV space)")
fig.tight_layout()
fig.savefig(OUT/"group075-uv-islands.png",dpi=180)
plt.close(fig)
# Texture inventory/contact sheet: candidate images are shown separately because MTL has no map links.
imgs=[]
for n in names:
    if n.lower().endswith((".png",".jpg",".jpeg",".tga",".bmp")):
        try:
            im=Image.open(io.BytesIO(texture_data[n])).convert("RGB")
            orig=im.size; im.thumbnail((300,190))
            imgs.append((n,im.copy(),orig))
        except Exception: pass
cw,ch=340,235
sheet=Image.new("RGB",(cw*3,ch*max(1,(len(imgs)+2)//3)),(38,42,48))
d=ImageDraw.Draw(sheet)
for i,(name,im,orig) in enumerate(imgs):
    x=(i%3)*cw; y=(i//3)*ch
    sheet.paste(im,(x+(cw-im.width)//2,y+5))
    d.text((x+8,y+198),name.split("/")[-1][:42],fill="white")
    d.text((x+8,y+215),f"{orig[0]} × {orig[1]}",fill="#cbd5e1")
sheet.save(OUT/"source-texture-candidates.jpg",quality=90)
mtl="\n".join(mtl_text)
summary={"obj":objname,"target_group":TARGET,"components_found":len(components),"uv_coordinate_count":len(UV),"components":report,"uv_index_audit":uv_audit,"texture_files":[{"name":n,"size":list(Image.open(io.BytesIO(texture_data[n])).size)} for n in names if n.lower().endswith((".png",".jpg",".jpeg"))],"mtl_has_map_directives":any(line.strip().lower().startswith(("map_kd ","map_bump ","bump ","map_ks ")) for line in mtl.splitlines()),"mtl_excerpt":mtl[:5000],"warning":"UV coordinates are preserved and visualized, but texture-to-material assignment is not asserted unless the source MTL explicitly links a texture map."}
(OUT/"group075-uv-report.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
print(json.dumps(summary,indent=2))
