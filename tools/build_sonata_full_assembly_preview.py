#!/usr/bin/env python3
"""Export every OBJ group from the original Sonata archive in one shared coordinate frame."""
import json, zipfile, struct, io
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image, ImageOps, ImageEnhance, ImageDraw

SRC = Path("source/Hyundai Sonata 2024 (1).zip")
OUT = Path("build/sonata-full-assembly")
TARGET_LENGTH = 16.0
KNOWN = {
    "desirefx_me_027": ("main_body_shell", "body"),
    "desirefx_me_067": ("roof_outer_panel", "body"),
    # Roof is a separate large exterior panel. Keep it painted, never glass.
    "desirefx_me_075": ("roof_panel", "body"),
    # Transparent glazing candidates identified as thin curved panes.
    "desirefx_me_051": ("side_window_frame", "window_trim"),
    "desirefx_me_053": ("front_windshield_glass_candidate", "glass"),
    "desirefx_me_074": ("window_divider_and_frame", "window_trim"),
    "desirefx_me_076": ("rear_quarter_window_glazing", "glass"),
    # Four repeated brake-area hardware sets around the wheel centers.
    # Kept as separate candidate parts; no UVs on most of these groups.
    "desirefx_me_004": ("brake_hardware_1a", "brake_hardware"),
    "desirefx_me_005": ("wheel_metal_detail_1", "metal_detail"),
    "desirefx_me_006": ("brake_hardware_1b", "brake_hardware"),
    "desirefx_me_007": ("brake_hardware_1c", "brake_hardware"),
    "desirefx_me_010": ("brake_hardware_2a", "brake_hardware"),
    "desirefx_me_011": ("wheel_metal_detail_2", "metal_detail"),
    "desirefx_me_012": ("brake_hardware_2b", "brake_hardware"),
    "desirefx_me_013": ("brake_hardware_2c", "brake_hardware"),
    "desirefx_me_016": ("brake_hardware_3a", "brake_hardware"),
    "desirefx_me_017": ("wheel_metal_detail_3", "metal_detail"),
    "desirefx_me_018": ("brake_hardware_3b", "brake_hardware"),
    "desirefx_me_019": ("brake_hardware_3c", "brake_hardware"),
    "desirefx_me_022": ("brake_hardware_4a", "brake_hardware"),
    "desirefx_me_023": ("wheel_metal_detail_4", "metal_detail"),
    "desirefx_me_024": ("brake_hardware_4b", "brake_hardware"),
    "desirefx_me_025": ("brake_hardware_4c", "brake_hardware"),
    # Two small mirrored parts at the side-mirror positions (no source UVs).
    "desirefx_me_062": ("side_mirror_glass_candidate", "mirror_glass"),
    "desirefx_me_063": ("side_mirror_housings", "mirror_housing"),
    # Four matching circular wheel-inner meshes (~317.5 x 317.5 x 55.4 source
    # units). Treat as brake-rotor candidates: cast-iron steel, not body gray.
    "desirefx_me_003": ("brake_rotor_1", "brake_rotor"),
    "desirefx_me_009": ("brake_rotor_2", "brake_rotor"),
    "desirefx_me_015": ("brake_rotor_3", "brake_rotor"),
    "desirefx_me_021": ("brake_rotor_4", "brake_rotor"),
    "desirefx_me_054": ("interior_candidate", "cabin"),
    "desirefx_me_028": ("rim_1", "rim"),
    "desirefx_me_031": ("rim_2", "rim"),
    "desirefx_me_041": ("rim_3", "rim"),
    "desirefx_me_045": ("rim_4", "rim"),
    "desirefx_me_029": ("tire_1", "tire"),
    "desirefx_me_033": ("tire_2", "tire"),
    "desirefx_me_043": ("tire_3", "tire"),
    "desirefx_me_047": ("tire_4", "tire"),
}
def load_source_textures(z, names):
    by_base = {Path(n).name.lower(): n for n in names}
    def read_image(base):
        path = by_base.get(base.lower())
        if not path:
            return None
        return Image.open(io.BytesIO(z.read(path))).convert("RGB")
    tire=read_image("Toyo_Proxes_CT01.jpg")
    tire_decal=None
    if tire is not None:
        gray=ImageOps.grayscale(tire)
        alpha=gray.point(lambda p: max(0,min(255,(105-p)*4)))
        tire_decal=Image.new("RGBA",tire.size,(190,195,200,0))
        tire_decal.putalpha(alpha)
    return {
        "tire_sidewall": tire,
        "tire_sidewall_decal": tire_decal,
        "rim_diffuse": read_image("diffuse.jpg"),
        "rim_bump": read_image("bump.jpg"),
        "rim_normal": read_image("normal.jpg"),
        "rim_specular": read_image("specular.jpg"),
        "scratch": read_image("Scratches.jpg"),
        "grunge": read_image("ottone_big_s.jpg"),
        "plate_greek": read_image("number.jpg"),
        "plate_uk": read_image("unnamed.jpg"),
    }

def save_uv_fit_preview(image, uv, faces, path, normals=None, sidewall_only=False, ring_only=False):
    if image is None or uv is None:
        return
    canvas=image.copy().convert("RGB")
    draw=ImageDraw.Draw(canvas)
    w,h=canvas.size
    mask=np.ones(len(faces),dtype=bool)
    if sidewall_only and normals is not None:
        mask &= np.abs(np.asarray(normals)[:,2])>0.62
    if ring_only:
        centers=np.asarray(uv)[np.asarray(faces)].mean(axis=1)
        radius=np.linalg.norm(centers-np.array([0.5,0.5]),axis=1)
        mask &= (radius>0.33)&(radius<0.495)
    selected=faces[mask]
    step=max(1,len(selected)//18000)
    for face in selected[::step]:
        pts=[]
        for idx in face:
            u,v=uv[int(idx)]
            pts.append((int(np.clip(u,0,1)*(w-1)),int((1-np.clip(v,0,1))*(h-1))))
        if len(pts)>=3: draw.line(pts+[pts[0]],fill=(255,0,0),width=1)
    canvas.save(path,quality=90)

def material(kind, textures):
    colors = {
        "body": ([225, 232, 240, 255], .22, .34),
        "cabin": ([34, 38, 42, 255], .04, .86),
        "rim": ([180, 190, 200, 255], .82, .27),
        "tire": ([24, 26, 28, 255], 0.0, .98),
        # Neutral dark cast iron rotor finish: metallic steel, moderately rough.
        "brake_rotor": ([78, 82, 86, 255], .68, .68),
        "brake_hardware": ([43, 47, 51, 255], .28, .76),
        "metal_detail": ([155, 162, 168, 255], .82, .34),
        "mirror_housing": ([185, 195, 205, 255], .48, .32),
        "mirror_glass": ([45, 56, 68, 255], .05, .58),
        "window_trim": ([72, 80, 88, 255], 0.0, .82),
        "glass": ([28, 41, 54, 255], .04, .24),
        "unclassified": ([92, 101, 110, 255], .18, .62),
    }
    if kind == "tire_sidewall":
        return trimesh.visual.material.PBRMaterial(
            name="Toyo sidewall lettering decal (masked; no scratches)",
            baseColorFactor=[255, 255, 255, 255],
            baseColorTexture=textures["tire_sidewall_decal"],
            metallicFactor=0.0,
            roughnessFactor=0.94,
            alphaMode="BLEND",
        )
    c, m, r = colors[kind]
    if kind == "tire":
        return trimesh.visual.material.PBRMaterial(
            name="Clean matte black automotive rubber",
            baseColorFactor=[24, 26, 28, 255],
            metallicFactor=0.0,
            roughnessFactor=0.96,
        )
    if kind == "rim":
        return trimesh.visual.material.PBRMaterial(
            name="Clean silver alloy wheel finish (no unverified radial maps)",
            baseColorFactor=[190, 198, 205, 255],
            metallicFactor=0.48,
            roughnessFactor=0.32,
        )
    if kind == "mirror_glass":
        return trimesh.visual.material.PBRMaterial(
            name="Matte dark opaque mirror glass",
            baseColorFactor=[45, 56, 68, 255],
            metallicFactor=0.05,
            roughnessFactor=0.58,
            alphaMode="OPAQUE",
            doubleSided=True,
        )
    if kind == "glass":
        return trimesh.visual.material.PBRMaterial(
            name="Dark tinted automotive glazing",
            baseColorFactor=[28, 41, 54, 255],
            metallicFactor=0.04,
            roughnessFactor=0.24,
            alphaMode="OPAQUE",
            doubleSided=True,
        )
    return trimesh.visual.material.PBRMaterial(
        name=f"Provisional {kind}",
        baseColorFactor=c,
        metallicFactor=m,
        roughnessFactor=r,
    )

def patch_glb_glass_alpha(glb_bytes):
    """Set stable opaque dark tint and double-sided flags for glazing."""
    magic, version, total_length = struct.unpack_from("<4sII", glb_bytes, 0)
    if magic != b"glTF" or version != 2:
        raise RuntimeError("Unexpected GLB header")
    json_length, json_type = struct.unpack_from("<I4s", glb_bytes, 12)
    if json_type != b"JSON":
        raise RuntimeError("GLB JSON chunk missing")
    document = json.loads(glb_bytes[20:20 + json_length].decode("utf-8"))
    changed = False
    for mat in document.get("materials", []):
        if mat.get("name") in ("Provisional tinted automotive glazing", "Dark tinted automotive glazing"):
            mat["alphaMode"] = "OPAQUE"
            mat["doubleSided"] = True
            mat["pbrMetallicRoughness"]["baseColorFactor"] = [0.11, 0.16, 0.22, 1.0]
            changed = True
    if not changed:
        raise RuntimeError("Glazing material was not found in exported GLB")
    encoded = json.dumps(document, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    encoded += b" " * ((4 - len(encoded) % 4) % 4)
    rest = glb_bytes[20 + json_length:]
    new_total = 12 + 8 + len(encoded) + len(rest)
    return struct.pack("<4sII", magic, version, new_total) + struct.pack("<I4s", len(encoded), b"JSON") + encoded + rest


def points_inside_polygon(points, polygon):
    x=points[:,0]; y=points[:,1]; inside=np.zeros(len(points),dtype=bool)
    for i in range(len(polygon)):
        x1,y1=polygon[i]; x2,y2=polygon[(i+1)%len(polygon)]
        inside ^= ((y1>y)!=(y2>y)) & (x < (x2-x1)*(y-y1)/(y2-y1+1e-20)+x1)
    return inside

def build_curved_side_glazing_from_frame(frame_mesh):
    """Build curved glass surfaces from the original 3D window-frame boundary loops."""
    from collections import defaultdict
    from scipy.spatial import Delaunay, ConvexHull
    from scipy.interpolate import RBFInterpolator
    topo=frame_mesh.copy()
    topo.merge_vertices(digits_vertex=5)
    edges=np.sort(topo.edges,axis=1)
    unique,counts=np.unique(edges,axis=0,return_counts=True)
    boundary=unique[counts==1]
    adj=defaultdict(set)
    for a,b in boundary:
        adj[int(a)].add(int(b)); adj[int(b)].add(int(a))
    seen=set(); panes=[]
    for start in adj:
        if start in seen: continue
        stack=[start]; comp=set()
        while stack:
            v=stack.pop()
            if v in comp: continue
            comp.add(v); seen.add(v); stack.extend(adj[v]-comp)
        if len(comp)<80 or len(comp)>160 or any(len(adj[v])!=2 for v in comp): continue
        first=min(comp); loop=[first]; prev=None; cur=first
        for _ in range(len(comp)+2):
            nxt=sorted(v for v in adj[cur] if v!=prev)
            if not nxt: break
            nxt=nxt[0] if nxt[0]!=first or len(nxt)==1 else nxt[-1]
            if nxt==first: break
            loop.append(nxt); prev,cur=cur,nxt
        if len(loop)!=len(comp): continue
        boundary3d=topo.vertices[np.asarray(loop,dtype=np.int64)].copy()
        lo=boundary3d.min(0); hi=boundary3d.max(0); size=hi-lo; center=(lo+hi)/2
        if size[0]<1.0 or size[1]<0.6 or size[2]>0.8 or abs(center[2])<1.8: continue
        # The source loop is the curved upper edge of the aperture, not
        # a closed glass outline. Complete it with the lower beltline edge.
        curve=boundary3d.copy()
        if curve[0,1]>curve[-1,1]:
            curve=curve[::-1].copy()
        p0=curve[0]; p1=curve[-1]
        bottom_y=min(float(p0[1]),float(p1[1]))
        base_count=max(16,int(np.ceil(abs(p1[0]-p0[0])/0.04))+1)
        base_x=np.linspace(p0[0],p1[0],base_count)
        base_z=np.linspace(p0[2],p1[2],base_count)
        base_points=np.column_stack([base_x,np.full(base_count,bottom_y),base_z])
        polygon=np.vstack([curve[:,[0,1]],[p1[0],bottom_y],[p0[0],bottom_y]])
        fit_xy=np.vstack([curve[:,[0,1]],base_points[:,[0,1]]])
        fit_z=np.concatenate([curve[:,2],base_points[:,2]])
        xy_unique, unique_idx=np.unique(np.round(fit_xy,6),axis=0,return_index=True)
        z_unique=fit_z[unique_idx]
        lo=np.array([min(curve[:,0].min(),p1[0],p0[0]),bottom_y,min(curve[:,2].min(),base_z.min())])
        hi=np.array([max(curve[:,0].max(),p1[0],p0[0]),curve[:,1].max(),max(curve[:,2].max(),base_z.max())])
        if len(xy_unique)<20: continue
        try:
            surface=RBFInterpolator(xy_unique,z_unique,kernel="thin_plate_spline",smoothing=1e-6,degree=1)
        except Exception as exc:
            raise RuntimeError(f"Could not fit curved side glazing surface: {exc}")
        spacing=0.035
        nx=max(3,int(np.ceil(size[0]/spacing))+1)
        ny=max(3,int(np.ceil(size[1]/spacing))+1)
        gx=np.linspace(lo[0],hi[0],nx)
        gy=np.linspace(lo[1],hi[1],ny)
        grid=np.array([(x,y) for x in gx for y in gy],dtype=np.float64)
        inside=points_inside_polygon(grid,polygon)
        inner_xy=grid[inside]
        if len(inner_xy)<20: raise RuntimeError("Insufficient interior samples for curved side glazing")
        inner_z=surface(inner_xy)
        inner_z=np.clip(inner_z,lo[2]-0.03,hi[2]+0.03)
        all_xy=np.vstack([polygon,inner_xy])
        polygon_z=np.concatenate([curve[:,2],[p1[2],p0[2]]])
        all_z=np.concatenate([polygon_z,inner_z])
        try:
            faces=Delaunay(all_xy).simplices
        except Exception as exc:
            raise RuntimeError(f"Could not triangulate curved side glazing: {exc}")
        centroids=all_xy[faces].mean(axis=1)
        keep=points_inside_polygon(centroids,polygon)
        faces=faces[keep]
        if len(faces)<150: raise RuntimeError(f"Curved window pane unexpectedly sparse: {len(faces)} triangles")
        side=1 if center[2]>0 else -1
        vertices=np.column_stack([all_xy,all_z])
        vertices[:,2]+=side*0.0015
        pane=trimesh.Trimesh(vertices=vertices,faces=faces,process=False)
        pane.visual=trimesh.visual.texture.TextureVisuals(
            uv=np.zeros((len(vertices),2),dtype=np.float32),material=material("glass",{}))
        panes.append({"mesh":pane,"side":side,"boundary_vertices":len(loop),
                      "interior_samples":len(inner_xy),"triangles":len(faces),
                      "bounds_min":lo.tolist(),"bounds_max":hi.tolist()})
    if len(panes)!=4:
        raise RuntimeError(f"Expected four original side-window boundary loops, found {len(panes)}")
    return panes


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(SRC) as z:
        obj = next(n for n in z.namelist() if n.lower().endswith(".obj"))
        textures = load_source_textures(z, z.namelist())
        V, UV, VN, groups = [], [], [], {}
        active = None
        for raw in z.open(obj):
            line = raw.decode("utf-8", "replace").strip()
            if not line or line.startswith("#"): continue
            if line.startswith("v "):
                p=line.split(); V.append([float(p[1]),float(p[2]),float(p[3])])
            elif line.startswith("vt "):
                p=line.split(); UV.append([float(p[1]),float(p[2])])
            elif line.startswith("vn "):
                p=line.split(); VN.append([float(p[1]),float(p[2]),float(p[3])])
            elif line.startswith(("o ","g ")):
                active=line[2:].strip()
                groups.setdefault(active, [])
            elif line.startswith("f ") and active:
                groups.setdefault(active, []).append(line.split()[1:])
    V=np.asarray(V,dtype=np.float64); UV=np.asarray(UV,dtype=np.float64); VN=np.asarray(VN,dtype=np.float64)
    # Use measured full-body length rather than arbitrary per-part centering.
    # X is the longitudinal axis in the supplied OBJ.
    body_group_faces = groups.get("desirefx_me_027", [])
    body_vi=[]
    for poly in body_group_faces:
        for t in poly:
            b=t.split("/")[0]; i=int(b); body_vi.append(i-1 if i>0 else len(V)+i)
    body_pts=V[np.asarray(body_vi,dtype=int)]
    xmin,xmax=body_pts[:,0].min(),body_pts[:,0].max()
    scale=TARGET_LENGTH/(xmax-xmin)
    gmin,gmax=V.min(axis=0),V.max(axis=0)
    origin=np.array([(xmin+xmax)/2.0,gmin[1],(gmin[2]+gmax[2])/2.0])
    scene=trimesh.Scene()
    preview_scene=trimesh.Scene()
    report=[]
    frame_mesh_for_glazing=None
    for gid, polygons in groups.items():
        if not polygons: continue
        lookup={}; outv=[]; outuv=[]; outvn=[]; faces=[]; missing=0; missing_normals=0; invalid=0
        for poly in polygons:
            ids=[]
            for token in poly:
                b=token.split("/")
                vi=int(b[0]); vi=vi-1 if vi>0 else len(V)+vi
                ti=-1; ni=-1
                if len(b)>1 and b[1]:
                    ti=int(b[1]); ti=ti-1 if ti>0 else len(UV)+ti
                if not (0<=vi<len(V)): invalid+=1; continue
                if not (0<=ti<len(UV)): missing+=1; ti=-1
                if len(b)>2 and b[2]:
                    ni=int(b[2]); ni=ni-1 if ni>0 else len(VN)+ni
                if not (0<=ni<len(VN)): missing_normals+=1; ni=-1
                key=(vi,ti,ni)
                if key not in lookup:
                    lookup[key]=len(outv); outv.append(V[vi]); outuv.append(UV[ti] if ti>=0 else [0,0]); outvn.append(VN[ni] if ni>=0 else [0,0,0])
                ids.append(lookup[key])
            if len(ids)>=3:
                for j in range(1,len(ids)-1): faces.append([ids[0],ids[j],ids[j+1]])
        if not faces: continue
        vv=(np.asarray(outv)-origin)*scale
        # Vehicle stands on Y=0, preserve every object's offset in the same frame.
        kind=KNOWN.get(gid,("","unclassified"))[1]
        name=KNOWN.get(gid,(gid,kind))[0]
        mesh=trimesh.Trimesh(vertices=vv,faces=np.asarray(faces),process=False)
        # Preserve the source OBJ vertex normals. Recomputing them as flat or
        # averaged normals was making large curved panels (especially roof and glass)
        # look rippled even when their source geometry was intact.
        if missing_normals == 0:
            normals=np.asarray(outvn,dtype=np.float64)
            lengths=np.linalg.norm(normals,axis=1)
            valid=lengths>1e-12
            normals[valid] /= lengths[valid,None]
            mesh.vertex_normals=normals
        else:
            mesh.vertex_normals=mesh.vertex_normals
        tire_parts=None
        if missing == 0:
            uv_array=np.asarray(outuv,dtype=np.float32)
            if gid=="desirefx_me_029":
                save_uv_fit_preview(textures.get("tire_sidewall"),uv_array,np.asarray(faces),OUT/"uv-fit-tire-029.png")
                save_uv_fit_preview(textures.get("tire_sidewall"),uv_array,np.asarray(faces),OUT/"uv-fit-tire-sidewall-029.png",mesh.face_normals,True)
                save_uv_fit_preview(textures.get("tire_sidewall"),uv_array,np.asarray(faces),OUT/"uv-fit-tire-sidewall-ring-029.png",mesh.face_normals,True,True)
            if gid=="desirefx_me_003":
                save_uv_fit_preview(textures.get("rim_diffuse"),uv_array,np.asarray(faces),OUT/"uv-fit-rotor-003.png")
            mesh.visual=trimesh.visual.texture.TextureVisuals(uv=uv_array,material=material(kind, textures))
            if False and kind=="tire" and textures.get("tire_sidewall_decal") is not None:
                face_array=np.asarray(faces,dtype=np.int64)
                face_uv=uv_array[face_array].mean(axis=1)
                radius=np.linalg.norm(face_uv-np.array([0.5,0.5]),axis=1)
                sidewall=(np.abs(mesh.face_normals[:,2])>0.62)&(radius>0.33)&(radius<0.495)
                if int(sidewall.sum())>100:
                    tire_parts=[]
                    for suffix,mask,mat_kind in (("tread",~sidewall,"tire"),("sidewall_branding",sidewall,"tire_sidewall")):
                        if not np.any(mask): continue
                        part=trimesh.Trimesh(vertices=vv.copy(),faces=face_array[mask].copy(),process=False)
                        if missing_normals==0:
                            part.vertex_normals=np.asarray(outvn,dtype=np.float64).copy()
                        part.visual=trimesh.visual.texture.TextureVisuals(uv=uv_array.copy(),material=material(mat_kind,textures))
                        tire_parts.append((suffix,part))
        else:
            # Even a uniform-color part without source UVs must keep a glTF
            # PBR material. ColorVisuals exported these no-UV meshes with
            # zero/transparent colors in the GLB, causing the black/odd
            # material glitches on the mirror and brake hardware. Supply
            # harmless placeholder UVs (no texture is sampled) and preserve
            # the full PBR baseColorFactor/metallic/roughness material.
            placeholder_uv=np.zeros((len(outv),2),dtype=np.float32)
            mesh.visual=trimesh.visual.texture.TextureVisuals(uv=placeholder_uv,material=material(kind, textures))
        if gid=="desirefx_me_051":
            frame_mesh_for_glazing=mesh
            scene.add_geometry(mesh,geom_name=name,node_name=name)
            preview_scene.add_geometry(mesh.copy(),geom_name=name,node_name=name)
        elif tire_parts:
            for suffix,part in tire_parts:
                part_name=f"{name}_{suffix}"
                scene.add_geometry(part,geom_name=part_name,node_name=part_name)
                preview_scene.add_geometry(part.copy(),geom_name=part_name,node_name=part_name)
        else:
            scene.add_geometry(mesh,geom_name=name,node_name=name)
            preview_scene.add_geometry(mesh.copy(),geom_name=name,node_name=name)
        report.append({
            "group":gid,"name":name,"material_class":kind,
            "source_faces":len(polygons),"triangles":len(faces),
            "missing_uv_corners":missing,"missing_normal_corners":missing_normals,"invalid_vertices":invalid,
            "bounds":np.array([vv.min(axis=0),vv.max(axis=0)]).round(5).tolist()
        })
    if frame_mesh_for_glazing is None:
        raise RuntimeError("Missing original side-window frame mesh")
    side_glass_panes=build_curved_side_glazing_from_frame(frame_mesh_for_glazing)
    generated_side_glazing=[]
    for idx,pane in enumerate(side_glass_panes,1):
        pane_name=f"curved_side_glass_pane_{idx}"
        scene.add_geometry(pane["mesh"],geom_name=pane_name,node_name=pane_name)
        preview_scene.add_geometry(pane["mesh"].copy(),geom_name=pane_name,node_name=pane_name)
        generated_side_glazing.append({"name":pane_name,"boundary_vertices":pane["boundary_vertices"],"interior_samples":pane["interior_samples"],"triangles":pane["triangles"],"bounds_min":pane["bounds_min"],"bounds_max":pane["bounds_max"],"method":"curved RBF surface interpolated from original 3D frame loop"})
    glb=patch_glb_glass_alpha(scene.export(file_type="glb"))
    (OUT/"sonata-all-76-groups.glb").write_bytes(glb)
    preview_glb=patch_glb_glass_alpha(preview_scene.export(file_type="glb"))
    (OUT/"sonata-all-76-groups-mobile-raw.glb").write_bytes(preview_glb)
    result={
        "source_obj":obj,"source_group_count":len(groups),
        "source_texture_policy":{
            "applied":{},
            "excluded":{"Toyo_Proxes_CT01.jpg":"excluded; source UV placement created an unwanted white sidewall ring, tires remain clean matte black", "Scratches.jpg":"user requested no scratches",
                        "ottone_big_s.jpg":"scratch/grunge-like map; excluded",
                        "number.jpg":"foreign Greek plate artwork; not applied",
                        "unnamed.jpg":"foreign UK plate artwork; not applied",
                        "bump.jpg":"unverified radial map; excluded",
                        "diffuse.jpg":"unverified radial brushed-metal pattern; excluded to prevent spoke-like artifacts",
                        "normal.jpg":"unverified radial normal map; excluded to prevent false surface relief",
                        "specular.jpg":"unverified radial reflection map; excluded",
                        },
            "body_paint":"Clean brighter metallic-silver PBR material only; archive contains no verified factory body-paint image."
        },"mobile_lod_profile":"100% source geometry for every OBJ group; no mesh decimation; four side-window panes fitted as curved surfaces from original 3D frame loops; groups 053/076 use dark opaque glazing; group 074 remains divider/trim; matte dark mirror face; clean silver PBR paint; no white tire decal; Draco compression in CI",
        "exported_group_count":len(report),"generated_side_glazing":generated_side_glazing,"total_triangles":sum(x["triangles"] for x in report)+sum(x["triangles"] for x in generated_side_glazing),
        "body_length_source_units":float(xmax-xmin),"target_body_length":TARGET_LENGTH,
        "scale":scale,"origin_source_units":origin.tolist(),
        "uv_complete_groups":sum(x["missing_uv_corners"]==0 for x in report),
        "groups":report,
        "mobile_lod_triangles":sum(len(g.faces) for g in preview_scene.geometry.values()),
        "mobile_lod_bytes_uncompressed":len(preview_glb),
        "mobile_lod_target_max_bytes":25*1024*1024,
        "mobile_lod_policy":{"all_groups_ratio":1.0,"method":"preserve every source triangle and vertex; preserve source vertex normals; high-contrast provisional silver PBR paint and tinted glazing; Draco compression only; no geometric simplification","source_master_modified":False},
        "limitations":[
            "All OBJ groups are included, but object names are not reliable semantic labels.",
            "Four repeated wheel-inner groups 003/009/015/021 receive a darker cast-iron rotor finish. Additional repeated wheel-area groups 004-007, 010-013, 016-019 and 022-025 receive provisional dark brake-hardware / metallic-detail finishes; exact caliper-vs-bracket sub-part identity is not proven by OBJ names.",
            "Groups 062 and 063 are paired mirror-position meshes. Group 062 is the two original oval mirror-face surfaces; group 063 contains the surrounding mirror shell/rim and stalk. The mirror face uses an opaque matte dark material to avoid the previous bright patchy reflection.",
            "Groups 027, 067 and 075 are painted exterior/roof panels. Group 051 is the original side-window surround/frame. Four curved side-glass surfaces are interpolated from the original 3D frame boundary loops, not flat convex-hull plates. Group 074 remains window divider/trim; group 076 is rear-quarter glazing and group 053 is the front-windshield glazing candidate.",
            "No supplied image textures are applied in this pass because their per-part UV mapping is not verified; radial maps previously caused unwanted wheel/surface patterns.",
            "Body paint, cabin, glass, lamps and trim use clean PBR material assignments; body paint is a clean provisional metallic silver, not an original factory texture. Tires remain clean matte black with no sidewall decal; scratch/grunge and unverified radial maps remain excluded.",
            "The original OBJ MTL does not link the supplied images to semantic vehicle parts. No factory texture-to-part mapping is claimed.",
            "This is a full-assembly inspection GLB, not a Minecraft addon.",
            "The original source ZIP is read-only."
        ]
    }
    (OUT/"sonata-all-groups-report.json").write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!="groups"},indent=2))
if __name__=="__main__": main()
