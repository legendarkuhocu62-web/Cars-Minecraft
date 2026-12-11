#!/usr/bin/env python3
"""Build a UV-preserving GLB audit scene from confirmed Sonata body/cabin/wheel OBJ groups."""
import io, json, zipfile
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image, ImageDraw

SRC=Path("source/Hyundai Sonata 2024 (1).zip")
OUT=Path("build/sonata-uv-preserved")
SELECTED={
 "desirefx_me_027":"body_shell",
 "desirefx_me_054":"cabin_candidate",
 "desirefx_me_028":"rim_front_left",
 "desirefx_me_031":"rim_front_right",
 "desirefx_me_041":"rim_rear_left",
 "desirefx_me_045":"rim_rear_right",
 "desirefx_me_029":"tire_front_left",
 "desirefx_me_033":"tire_front_right",
 "desirefx_me_043":"tire_rear_left",
 "desirefx_me_047":"tire_rear_right",
}
SCALE=16.0/1000.0

def main():
 OUT.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(SRC) as z:
  objname=next(n for n in z.namelist() if n.lower().endswith(".obj"))
  verts=[]; uvs=[]; groups={}; current="(default)"
  for raw in z.open(objname):
   s=raw.decode("utf-8","replace").strip()
   if not s or s.startswith("#"): continue
   if s.startswith("v "):
    p=s.split(); verts.append([float(p[1]),float(p[2]),float(p[3])])
   elif s.startswith("vt "):
    p=s.split(); uvs.append([float(p[1]),float(p[2])])
   elif s.startswith(("o ","g ")):
    current=s[2:].strip() or "(unnamed)"
   elif s.startswith("f ") and current in SELECTED:
    groups.setdefault(current,[]).append(s.split()[1:])
 V=np.asarray(verts,dtype=np.float64); UV=np.asarray(uvs,dtype=np.float64)
 scene=trimesh.Scene()
 report=[]
 for group,triangles in groups.items():
  # OBJ face corners are independently indexed; duplicate vertices at UV seams.
  lookup={}; outv=[]; outuv=[]; faces=[]; missing=0
  for poly in triangles:
   corners=[]
   for token in poly:
    bits=token.split("/")
    vi=int(bits[0]); vi=vi-1 if vi>0 else len(V)+vi
    ti=None
    if len(bits)>1 and bits[1]:
     ti=int(bits[1]); ti=ti-1 if ti>0 else len(UV)+ti
    if ti is None or not 0<=ti<len(UV):
     missing+=1; ti=-1
    key=(vi,ti)
    if key not in lookup:
     lookup[key]=len(outv); outv.append(V[vi]); outuv.append(UV[ti] if ti>=0 else [0.0,0.0])
    corners.append(lookup[key])
   for i in range(1,len(corners)-1):
    faces.append([corners[0],corners[i],corners[i+1]])
  if not faces: continue
  vv=np.asarray(outv,dtype=np.float64)
  bounds=np.array([vv.min(axis=0),vv.max(axis=0)])
  center=(bounds[0]+bounds[1])/2
  vv[:,0]=(vv[:,0]-center[0])*SCALE
  vv[:,1]=(vv[:,1]-bounds[0,1])*SCALE
  vv[:,2]=(vv[:,2]-center[2])*SCALE
  mesh=trimesh.Trimesh(vertices=vv,faces=np.asarray(faces),process=False)
  mesh.visual=trimesh.visual.texture.TextureVisuals(uv=np.asarray(outuv,dtype=np.float32))
  mesh.metadata["source_obj_group"]=group
  scene.add_geometry(mesh,geom_name=SELECTED[group],node_name=SELECTED[group])
  report.append({"source_group":group,"part":SELECTED[group],"source_faces":len(triangles),"export_triangles":len(faces),"vertices_with_uv_seams":len(vv),"missing_uv_corners":missing,"uv_preserved":missing==0})
 glb=scene.export(file_type="glb")
 (OUT/"sonata-body-cabin-wheels-uv.glb").write_bytes(glb)
 # Simple source-coordinate silhouette preview for checking group alignment.
 import matplotlib
 matplotlib.use("Agg")
 import matplotlib.pyplot as plt
 fig,axs=plt.subplots(1,2,figsize=(14,5),dpi=140)
 colors={"body_shell":"#607d8b","cabin_candidate":"#90a4ae","rim_front_left":"#ef6c00","rim_front_right":"#ef6c00","rim_rear_left":"#ef6c00","rim_rear_right":"#ef6c00","tire_front_left":"#263238","tire_front_right":"#263238","tire_rear_left":"#263238","tire_rear_right":"#263238"}
 for g,name in SELECTED.items():
  if g not in groups: continue
  # Plot every 8th referenced vertex for a quick orthographic QA silhouette.
  pts=[]
  for poly in groups[g][::8]:
   for tok in poly:
    b=tok.split("/"); idx=int(b[0]); idx=idx-1 if idx>0 else len(V)+idx
    if 0<=idx<len(V): pts.append(V[idx])
  if not pts: continue
  p=np.asarray(pts)
  axs[0].scatter(p[:,0],p[:,1],s=.06,c=colors[name],alpha=.45)
  axs[1].scatter(p[:,0],p[:,2],s=.06,c=colors[name],alpha=.45)
 for ax,title in zip(axs,["Side: length × height","Top: length × width"]):
  ax.set_aspect("equal"); ax.grid(alpha=.2); ax.set_title(title)
 fig.suptitle("Hyundai Sonata 2024 — UV-preserved body/cabin/wheel parts")
 fig.tight_layout()
 fig.savefig(OUT/"sonata-uv-preserved-parts-preview.png")
 plt.close(fig)
 summary={"source_obj":objname,"selected_groups":len(report),"source_uv_coordinates":len(UV),"parts":report,"total_export_triangles":sum(x["export_triangles"] for x in report),"uv_preserved_groups":sum(x["uv_preserved"] for x in report),"glb_bytes":len(glb),"note":"UV indices and per-group boundaries are retained. The source archive is read-only. This GLB is an inspection artifact, not a Bedrock addon."}
 (OUT/"sonata-uv-preserved-report.json").write_text(json.dumps(summary,indent=2))
 print(json.dumps(summary,indent=2))
if __name__=="__main__": main()
