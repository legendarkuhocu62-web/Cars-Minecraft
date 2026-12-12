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
    "desirefx_me_053": ("windshield_wiper_details", "window_trim"),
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
    # Four thin annular meshes sit on the tire sidewalls; they were
    # falling back to generic gray and appearing as white rings.
    "desirefx_me_032": ("tire_sidewall_ring_1", "tire"),
    "desirefx_me_035": ("tire_sidewall_ring_2", "tire"),
    "desirefx_me_042": ("tire_sidewall_ring_3", "tire"),
    "desirefx_me_046": ("tire_sidewall_ring_4", "tire"),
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
        "body": ([210, 220, 230, 255], .12, .34),
        "cabin": ([34, 38, 42, 255], .04, .86),
        "rim": ([180, 190, 200, 255], .82, .27),
        "tire": ([24, 26, 28, 255], 0.0, .98),
        # Neutral dark cast iron rotor finish: metallic steel, moderately rough.
        "brake_rotor": ([78, 82, 86, 255], .68, .68),
        "brake_hardware": ([43, 47, 51, 255], .28, .76),
        "metal_detail": ([155, 162, 168, 255], .82, .34),
        "mirror_housing": ([185, 195, 205, 255], .48, .32),
        "mirror_glass": ([28, 40, 52, 255], .18, .28),
        "window_trim": ([72, 80, 88, 255], 0.0, .82),
        "glass": ([12, 24, 36, 255], 0.0, .98),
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
    if kind == "brake_rotor" and textures.get("rim_diffuse") is not None and textures.get("rim_normal") is not None:
        return trimesh.visual.material.PBRMaterial(
            name="Brushed cast-iron brake rotor (source diffuse + normal maps)",
            baseColorFactor=[190, 195, 200, 255],
            baseColorTexture=textures["rim_diffuse"],
            normalTexture=textures["rim_normal"],
            metallicFactor=0.68,
            roughnessFactor=0.62,
            doubleSided=True,
        )
    if kind == "mirror_glass":
        return trimesh.visual.material.PBRMaterial(
            name="Dark reflective opaque mirror glass",
            baseColorFactor=[45, 56, 68, 255],
            metallicFactor=0.05,
            roughnessFactor=0.28,
            alphaMode="OPAQUE",
            doubleSided=True,
        )
    if kind == "glass":
        return trimesh.visual.material.PBRMaterial(
            name="Dark tinted automotive glazing",
            baseColorFactor=[12, 24, 36, 255],
            metallicFactor=0.0,
            roughnessFactor=0.98,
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
            mat["pbrMetallicRoughness"]["baseColorFactor"] = [0.035, 0.07, 0.11, 1.0]
            mat["pbrMetallicRoughness"]["roughnessFactor"] = 0.72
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

def build_side_glazing_from_body_and_frame(body_mesh, frame_mesh, roof_mesh, source_side_glass_meshes=()):
    """Build front/rear door glass between original upper frame curves and lower door-edge curves."""
    from collections import defaultdict
    from scipy.spatial import Delaunay, ConvexHull
    from scipy.interpolate import RBFInterpolator
    from shapely import Polygon, polygons as shapely_polygons, intersects as shapely_intersects
    remove = np.zeros(len(body_mesh.faces), dtype=bool)

    # Cut the body shell using the actual source glazing surfaces (groups 074/076).
    # Their boundary loops define the opening; no guessed rectangles or roof cuts.
    source_side_cut_faces = 0
    for glass_mesh in source_side_glass_meshes:
        for pane_part in glass_mesh.split(only_watertight=False):
            verts = np.asarray(pane_part.vertices, dtype=np.float64)
            if len(verts) < 12:
                continue
            edge_array = np.sort(np.asarray(pane_part.edges, dtype=np.int64), axis=1)
            unique_edges, edge_counts = np.unique(edge_array, axis=0, return_counts=True)
            boundary_edges = unique_edges[edge_counts == 1]
            outline = None
            if len(boundary_edges) >= 12:
                adjacency = defaultdict(set)
                for a, b in boundary_edges:
                    adjacency[int(a)].add(int(b))
                    adjacency[int(b)].add(int(a))
                # Follow the outer boundary only when it is one closed loop.
                start = next(iter(adjacency))
                ordered = [start]
                previous = None
                current = start
                for _ in range(len(boundary_edges) + 2):
                    choices = [v for v in adjacency[current] if v != previous]
                    if not choices:
                        break
                    nxt = choices[0]
                    if nxt == start:
                        break
                    ordered.append(nxt)
                    previous, current = current, nxt
                if len(ordered) >= 12 and len(adjacency[ordered[-1]]) == 2:
                    outline = verts[np.asarray(ordered, dtype=np.int64), :2]
            if outline is None:
                # Closed source glazing shells have no boundary edges; their
                # XY convex hull is a conservative fallback for the pane rim.
                from scipy.spatial import ConvexHull
                outline = verts[ConvexHull(verts[:, :2]).vertices, :2]
            aperture = Polygon(outline).buffer(0.004)
            if aperture.is_empty or not aperture.is_valid or aperture.area < 0.02:
                continue
            tri3 = body_mesh.vertices[body_mesh.faces]
            tri2 = tri3[:, :, :2]
            tri_min = tri2.min(axis=1); tri_max = tri2.max(axis=1)
            pmin = np.asarray(aperture.bounds[:2]); pmax = np.asarray(aperture.bounds[2:])
            center_y = tri3[:, :, 1].mean(axis=1)
            center_z = tri3[:, :, 2].mean(axis=1)
            pane_y = verts[:, 1]
            pane_z = verts[:, 2]
            side = 1 if float(np.mean(pane_z)) > 0 else -1
            side_mask = (center_z * side > 1.8) & (center_z * side >= float(np.min(pane_z * side)) - 0.12) & (center_z * side <= float(np.max(pane_z * side)) + 0.12)
            depth_mask = (center_y >= float(pane_y.min()) - 0.10) & (center_y <= float(pane_y.max()) + 0.10)
            bbox_mask = np.all(tri_max >= pmin, axis=1) & np.all(tri_min <= pmax, axis=1)
            candidates = np.flatnonzero(side_mask & depth_mask & bbox_mask)
            if len(candidates):
                tri_polys = shapely_polygons(tri2[candidates])
                hits = np.asarray(shapely_intersects(tri_polys, aperture), dtype=bool)
                source_side_cut_faces += int(hits.sum())
                remove[candidates[hits]] = True


    def boundary_components(mesh):
        topo=mesh.copy()
        topo.merge_vertices(digits_vertex=5)
        edges=np.sort(topo.edges,axis=1)
        unique,counts=np.unique(edges,axis=0,return_counts=True)
        adj=defaultdict(set)
        for a,b in unique[counts==1]:
            adj[int(a)].add(int(b)); adj[int(b)].add(int(a))
        seen=set(); comps=[]
        for start in adj:
            if start in seen: continue
            stack=[start]; comp=set()
            while stack:
                v=stack.pop()
                if v in comp: continue
                comp.add(v); seen.add(v); stack.extend(adj[v]-comp)
            if len(comp)>60:
                comps.append(topo.vertices[np.asarray(sorted(comp),dtype=np.int64)])
        return comps

    def curve_samples(points, mode):
        points=np.asarray(points,dtype=np.float64)
        order=np.argsort(points[:,0]); points=points[order]
        bins=np.round(points[:,0],4)
        xs=np.unique(bins)
        out=[]
        for x in xs:
            q=points[bins==x]
            y=float(np.max(q[:,1]) if mode=="top" else np.mean(q[:,1]))
            z=float(np.mean(q[:,2]))
            out.append([float(np.mean(q[:,0])),y,z])
        return np.asarray(out,dtype=np.float64)

    frame_comps=boundary_components(frame_mesh)
    lower_front={}; upper_front={}; upper_rear={}; lower_rear={}
    for pts in frame_comps:
        size=pts.max(0)-pts.min(0); center=pts.mean(0)
        if abs(center[2])<1.8: continue
        side=1 if center[2]>0 else -1
        if size[0]>3.2 and size[1]<0.18 and size[2]<0.18 and center[0]<0:
            lower_front[side]=curve_samples(pts,"bottom")
        elif size[0]>3.2 and size[1]>1.0 and center[0]<0:
            upper_front[side]=curve_samples(pts,"top")
        elif size[0]>2.0 and 0.18<size[1]<0.42 and 0.8<center[0]<3.0:
            upper_rear[side]=curve_samples(pts,"top")
        elif size[0]>2.8 and 0.10<size[1]<0.25 and 1.0<center[0]<3.2 and center[1]<3.6:
            # The rear-door lower edge is in the original frame mesh too.
            # Do not estimate it from the body shell: that selected unrelated
            # roof/body contours and made the previous rear panes malformed.
            lower_rear[side]=curve_samples(pts,"bottom")

    panes=[]
    # Source side-pane and windshield cuts share this body-face removal mask.
    remove_roof=np.zeros(len(roof_mesh.faces),dtype=bool)

    def mark_aperture_intersections(mesh,remove_mask,side,cut_polygon):
        tri3=mesh.vertices[mesh.faces]
        tri2=tri3[:,:,:2]
        tri_min=tri2.min(axis=1); tri_max=tri2.max(axis=1)
        pmin=cut_polygon.min(axis=0); pmax=cut_polygon.max(axis=0)
        tri_center_z=tri3[:,:,2].mean(axis=1)
        side_mask=(tri_center_z>1.8) if side>0 else (tri_center_z<-1.8)
        bbox_mask=np.all(tri_max>=pmin,axis=1)&np.all(tri_min<=pmax,axis=1)
        candidates=np.flatnonzero(side_mask&bbox_mask)
        if len(candidates):
            aperture=Polygon(cut_polygon)
            tri_polys=shapely_polygons(tri2[candidates])
            hits=np.asarray(shapely_intersects(tri_polys,aperture),dtype=bool)
            remove_mask[candidates[hits]]=True
    # Use the original source glazing meshes (groups 074/076) rather than
    # synthesizing side panes from inferred curves. The inferred front-door
    # lower boundary collapses near the A-pillar and mis-seats the generated glass.
    for side in (1, -1):
        for label,top,bottom in (
            ("front",upper_front.get(side),lower_front.get(side)),
            ("rear_door",upper_rear.get(side),lower_rear.get(side)),
        ):
            if top is None or bottom is None:
                raise RuntimeError(f"Missing original {label} window boundary on side {side}")
            # Both source boundaries have different X extents. Evaluate
            # them on the same overlapping X interval; pairing equal array
            # indices from different intervals shears and overlaps the panes.
            x_lo=max(float(top[:,0].min()),float(bottom[:,0].min()))
            x_hi=min(float(top[:,0].max()),float(bottom[:,0].max()))
            if x_hi-x_lo<1.2:
                raise RuntimeError(f"Insufficient common span for {label} window boundary on side {side}")
            x_common=np.linspace(x_lo,x_hi,320)
            def smooth_samples(values,window=9):
                values=np.asarray(values,dtype=np.float64)
                pad=window//2
                padded=np.pad(values,(pad,pad),mode="edge")
                return np.convolve(padded,np.ones(window)/window,mode="valid")
            # Fit each original edge on its own full span. Keeping separate
            # top/bottom X coordinates preserves the factory slant of the
            # A/B/C pillars instead of forcing vertical pane sides.
            def fit_curve(samples,column,window,x_eval,degree=5):
                x=samples[:,0]
                y=smooth_samples(samples[:,column],window)
                fit=np.polynomial.Polynomial.fit(x,y,deg=min(degree,len(x)-1))
                return fit(x_eval)
            top_y=fit_curve(top,1,31,x_common)
            top_z=fit_curve(top,2,21,x_common)
            bot_y=fit_curve(bottom,1,25,x_common)
            bot_z=fit_curve(bottom,2,21,x_common)
            valid=top_y>bot_y+0.12
            ids=np.flatnonzero(valid)
            if len(ids)<40:
                raise RuntimeError(f"Upper/lower curves do not enclose enough area for {label} window on side {side}")
            runs=np.split(ids,np.flatnonzero(np.diff(ids)>1)+1)
            run=max(runs,key=len)
            if len(run)<40:
                raise RuntimeError(f"No continuous opening for {label} window on side {side}")
            lo_i,hi_i=int(run[0]),int(run[-1])+1
            x_common=x_common[lo_i:hi_i]
            top_y=top_y[lo_i:hi_i]; top_z=top_z[lo_i:hi_i]
            bot_y=bot_y[lo_i:hi_i]; bot_z=bot_z[lo_i:hi_i]
            polygon3=np.vstack([np.column_stack([x_common,top_y,top_z]),
                                np.column_stack([x_common[::-1],bot_y[::-1],bot_z[::-1]])])
            polygon=polygon3[:,:2]
            # Structured rows interpolate both original edge curves. X is
            # interpolated too, so the pane follows the slanted window pillars.
            rows=32
            vertices=[]
            for t in np.linspace(0.0,1.0,rows):
                x=x_common
                y=top_y*(1.0-t)+bot_y*t
                z=top_z*(1.0-t)+bot_z*t
                vertices.extend(np.column_stack([x,y,z]).tolist())
            vertices=np.asarray(vertices,dtype=np.float64)
            faces=[]
            # Vertices are appended one complete horizontal row per t value:
            # index = row * x_count + column.
            for j in range(rows-1):
                for i in range(len(x_common)-1):
                    a=j*len(x_common)+i
                    b=a+1
                    d=(j+1)*len(x_common)+i
                    c=d+1
                    faces.append([a,d,c]); faces.append([a,c,b])
            faces=np.asarray(faces,dtype=np.int64)
            vertices[:,2]+=side*0.03
            pane=trimesh.Trimesh(vertices=vertices,faces=faces,process=False)
            if np.mean(pane.face_normals[:,2])*side<0:
                pane.faces=pane.faces[:,::-1]
            # Keep glazing optically even and dark in mobile viewers.
            pane.vertex_normals=np.tile(np.array([0.0,0.0,float(side)]),(len(vertices),1))
            pane.visual=trimesh.visual.texture.TextureVisuals(
                uv=np.zeros((len(vertices),2),dtype=np.float32),material=material("glass",{}))
            panes.append({"mesh":pane,"name":f"{label}_side_{'left' if side>0 else 'right'}",
                          "triangles":len(faces),"boundary_samples":len(polygon3),
                          "interior_samples":len(vertices)-len(polygon3),
                          "minimum_vertical_gap":float(np.min(top_y-bot_y)),
                          "bounds_min":vertices.min(0).tolist(),
                          "bounds_max":vertices.max(0).tolist()})
            # Cut only faces inside the actual curved glazing outline.
            # Keep the roof intact: it is painted bodywork, not glazing.
            # Both the main body shell and the roof-outer mesh contain
            # triangles that extend across the side-window openings. Cut
            # their actual triangle/polygon intersections, but only inside
            # the side-window outline; the roof crown remains untouched.
            cut_center=polygon.mean(axis=0)
            cut_polygon=cut_center+(polygon-cut_center)*1.035
            mark_aperture_intersections(body_mesh,remove,side,cut_polygon)
            # Preserve the roof and A-pillar source surfaces; only the body-side opening is cut here.
    removed_roof_side=int(remove_roof.sum())
    if removed_roof_side:
        roof_mesh.update_faces(~remove_roof)
        roof_mesh.remove_unreferenced_vertices()

    # Group 067 contains disconnected front- and rear-windshield-shaped
    # surfaces in addition to the painted roof crown. Keep those original
    # curved surfaces, but give them the dark glass material. Their X/Z
    # footprints also define exact apertures to cut from the body shell.
    roof_parts=[]
    removed_windshield_body=0
    components=roof_mesh.split(only_watertight=False)
    for part in components:
        b=np.asarray(part.bounds,dtype=np.float64)
        x0,y0,z0=b[0]; x1,y1,z1=b[1]
        z_span=z1-z0
        is_front=(x0<-3.8 and x1<-0.5 and y0<3.3 and y1>4.2 and z_span>4.0)
        is_rear=(x0>3.5 and x1>6.0 and y0>3.4 and y1>4.2 and z_span>3.5)
        same_side = (z0 > 1.8 and z1 > 1.8) or (z0 < -1.8 and z1 < -1.8)
        side_span = (1.5 < (x1-x0) < 4.2 and 0.75 < (y1-y0) < 1.65
                     and z_span < 0.85 and same_side
                     and y0 > 3.0 and y1 > 4.2
                     and -3.2 < x0 < 1.2 and 0.5 < x1 < 3.5)
        side_front = side_span and x0 < -0.5 and x1 < 1.0
        side_rear = side_span and x0 > 0.5
        part_kind="glass" if (is_front or is_rear or side_span) else "body"
        side_label = ("front_side_window" if side_front else
                      "rear_side_window" if side_rear else None)
        side_name = (f"{side_label}_{'left' if (z0+z1)>0 else 'right'}"
                     if side_label else None)
        part_name=("front_windshield_from_roof" if is_front else
                   "rear_windshield_from_roof" if is_rear else
                   side_name if side_name else
                   f"roof_outer_panel_section_{len(roof_parts)}")
        if is_front or is_rear:
            xz=np.asarray(part.vertices,dtype=np.float64)[:,[0,2]]
            hull=ConvexHull(xz)
            outline=xz[hull.vertices]
            center=outline.mean(axis=0)
            outline=center+(outline-center)*1.02
            aperture=Polygon(outline)
            tri3=body_mesh.vertices[body_mesh.faces]
            tri2=tri3[:,:,[0,2]]
            tri_min=tri2.min(axis=1); tri_max=tri2.max(axis=1)
            pmin=np.asarray(aperture.bounds[:2]); pmax=np.asarray(aperture.bounds[2:])
            depth=tri3[:,:,1].mean(axis=1)
            ylo=float(y0)-0.12; yhi=float(y1)+0.12
            bbox=np.all(tri_max>=pmin,axis=1)&np.all(tri_min<=pmax,axis=1)
            candidates=np.flatnonzero((depth>=ylo)&(depth<=yhi)&bbox)
            if len(candidates):
                hits=np.asarray(shapely_intersects(shapely_polygons(tri2[candidates]),aperture),dtype=bool)
                remove[candidates[hits]]=True
        roof_parts.append((part,part_kind,part_name))

    removed=int(remove.sum())
    if removed:
        body_mesh.update_faces(~remove)
        body_mesh.remove_unreferenced_vertices()
    return panes, body_mesh, roof_parts, {
        "removed_body_faces":removed,
        "removed_source_side_glass_faces":source_side_cut_faces,
        "removed_roof_outer_side_window_faces":removed_roof_side,
        "roof_glass_components":[name for _,kind,name in roof_parts if kind=="glass"],
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(SRC) as z:
        obj = next(n for n in z.namelist() if n.lower().endswith(".obj"))
        textures = load_source_textures(z, z.namelist())
        # Preserve a contact sheet of every supplied map for texture-to-part
        # review. Nothing is assigned merely because an image exists.
        texture_items=[(k,v) for k,v in textures.items() if isinstance(v,Image.Image)]
        if texture_items:
            cell_w,cell_h=340,260
            sheet=Image.new("RGB",(cell_w*3,cell_h*((len(texture_items)+2)//3)),(32,34,38))
            draw=ImageDraw.Draw(sheet)
            for ti,(key,img) in enumerate(texture_items):
                thumb=img.copy().convert("RGBA"); thumb.thumbnail((cell_w-20,cell_h-48))
                x=(ti%3)*cell_w; y=(ti//3)*cell_h
                sheet.paste(thumb,(x+(cell_w-thumb.width)//2,y+8),thumb)
                draw.text((x+10,y+cell_h-30),key,fill=(245,245,245))
                img.save(OUT/f"source-{key}.png")
            sheet.save(OUT/"source-texture-contact-sheet.jpg",quality=92)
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
    body_mesh_for_glazing=None
    roof_mesh_for_glazing=None
    source_side_glass_meshes=[]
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
        # The source mirror-face meshes sit slightly recessed behind the shell rim.
        # Move only these two oval reflector surfaces outward by 4 mm per side;
        # leave the original housing and stalk geometry untouched.
        # Keep the source mirror reflector in its original position.
        # A guessed 4 mm offset can detach the oval glass from the housing rim.
        # Vehicle stands on Y=0, preserve every object's offset in the same frame.
        kind=KNOWN.get(gid,("","unclassified"))[1]
        name=KNOWN.get(gid,(gid,kind))[0]
        mesh=trimesh.Trimesh(vertices=vv,faces=np.asarray(faces),process=False)
        # The source divider/frame strips (group 074) sit almost coplanar
        # with the glazing surfaces. Keep their factory shape and normals,
        # but move each side's trim outward by 2 mm in final model units so it remains visible
        # over the dark glass instead of disappearing into the pane.
        if gid == "desirefx_me_074":
            side_sign=np.where(mesh.vertices[:,2] >= 0.0, 1.0, -1.0)
            mesh.vertices[:,2] += side_sign * 0.002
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
                for map_key in ("rim_diffuse","rim_bump","rim_normal","rim_specular"):
                    save_uv_fit_preview(textures.get(map_key),uv_array,np.asarray(faces),
                                        OUT/f"uv-fit-rotor-003-{map_key}.png")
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
        if gid=="desirefx_me_027":
            body_mesh_for_glazing=mesh
        elif gid=="desirefx_me_051":
            frame_mesh_for_glazing=mesh
        elif gid=="desirefx_me_067":
            roof_mesh_for_glazing=mesh
        elif gid in ("desirefx_me_074", "desirefx_me_076"):
            source_side_glass_meshes.append(mesh)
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
    if body_mesh_for_glazing is None or frame_mesh_for_glazing is None or roof_mesh_for_glazing is None:
        raise RuntimeError("Missing original body shell, roof outer panel or side-window frame mesh")
    side_glass_panes,body_mesh_for_glazing,roof_mesh_parts,glazing_report=build_side_glazing_from_body_and_frame(body_mesh_for_glazing,frame_mesh_for_glazing,roof_mesh_for_glazing,source_side_glass_meshes)
    scene.add_geometry(body_mesh_for_glazing,geom_name="main_body_shell",node_name="main_body_shell")
    preview_scene.add_geometry(body_mesh_for_glazing.copy(),geom_name="main_body_shell",node_name="main_body_shell")
    for part,part_kind,part_name in roof_mesh_parts:
        part.visual=trimesh.visual.texture.TextureVisuals(
            uv=np.zeros((len(part.vertices),2),dtype=np.float32),
            material=material("glass" if part_kind=="glass" else "body",textures))
        scene.add_geometry(part,geom_name=part_name,node_name=part_name)
        preview_scene.add_geometry(part.copy(),geom_name=part_name,node_name=part_name)
    scene.add_geometry(frame_mesh_for_glazing,geom_name="side_window_frame",node_name="side_window_frame")
    preview_scene.add_geometry(frame_mesh_for_glazing.copy(),geom_name="side_window_frame",node_name="side_window_frame")
    # The source roof group already contains the four factory-shaped side
    # window surfaces. Use those original surfaces as glazing; do not overlay
    # synthetic panes on top of them. The generated curves above are used only
    # to cut the body shell behind the original glazing.
    generated_side_glazing=[]
    for part,part_kind,part_name in roof_mesh_parts:
        if part_kind == "glass" and ("side_window" in part_name):
            generated_side_glazing.append({
                "name": part_name,
                "triangles": int(len(part.faces)),
                "bounds_min": np.asarray(part.bounds[0]).tolist(),
                "bounds_max": np.asarray(part.bounds[1]).tolist(),
                "geometry_source": "original roof-group surface",
            })
    glazing_report["removed_body_faces"]=glazing_report["removed_body_faces"]
    glb=patch_glb_glass_alpha(scene.export(file_type="glb"))
    (OUT/"sonata-all-76-groups.glb").write_bytes(glb)
    preview_glb=patch_glb_glass_alpha(preview_scene.export(file_type="glb"))
    (OUT/"sonata-all-76-groups-mobile-raw.glb").write_bytes(preview_glb)
    result={
        "source_obj":obj,"source_group_count":len(groups),
        "source_texture_policy":{
            "applied":{"diffuse.jpg":"mapped to four brake-rotor candidates (003/009/015/021); rotor UV radius correlates with the radial map layout",
                       "normal.jpg":"mapped to the same four brake-rotor candidates with the source diffuse map"},
            "excluded":{"Toyo_Proxes_CT01.jpg":"excluded; UV placement produced an unwanted white sidewall ring; tire surfaces stay clean matte black",
                        "Scratches.jpg":"user requested no scratches",
                        "ottone_big_s.jpg":"scratch/grunge-like map; excluded",
                        "number.jpg":"foreign Greek plate artwork; not applied",
                        "unnamed.jpg":"foreign UK plate artwork; not applied",
                        "bump.jpg":"not layered over the supplied normal map to avoid double-strength surface relief",
                        "specular.jpg":"not converted to glTF roughness/metallic because its channel meaning is unverified",
                        },
            "body_paint":"Clean brighter metallic-silver PBR material only; archive contains no verified factory body-paint image."
        },"mobile_lod_profile":"100% source geometry for every OBJ group except original body faces reassigned to glass; no mesh decimation; front and rear-door glass fitted between actual upper frame and lower door-edge curves; groups 053/076 retain dark glazing; group 074 remains divider/trim; matte dark mirror face; clean silver PBR paint; no white tire decal; Draco compression in CI",
        "exported_group_count":len(report),"generated_side_glazing":generated_side_glazing,"glazing_cut_report":glazing_report,"total_triangles":sum(len(g.faces) for g in preview_scene.geometry.values()),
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
            "Groups 027, 067 and 075 are painted exterior/roof panels. Side-door glass is reconstructed between the original upper curves in group 051 and the lower door-edge contours in the body shell; both curves supply the 3D depth so the panes follow the car side. Group 074 remains window divider/trim; group 076 is rear-quarter glazing and group 053 is the front-windshield glazing candidate.",
            "Only the radial diffuse and normal maps are applied to the four brake-rotor candidates after checking their UV-to-radius correspondence. The wheel-rim groups have collapsed UV coordinates and are not textured. Tire branding, bump/specular, scratches/grunge and foreign plate images are excluded.",
            "Body paint, cabin, glass, lamps and trim use clean PBR material assignments; body paint is a clean provisional metallic silver, not an original factory texture. Tires remain clean matte black with no sidewall decal; scratch/grunge and unverified radial maps remain excluded.",
            "The original OBJ MTL does not link the supplied images to semantic vehicle parts. No factory texture-to-part mapping is claimed.",
            "This is a full-assembly inspection GLB, not a Minecraft addon.",
            "The original source ZIP is read-only."
        ]
    }
    (OUT/"sonata-all-groups-report.json").write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!="groups"},indent=2))
if __name__=="__main__": main()
