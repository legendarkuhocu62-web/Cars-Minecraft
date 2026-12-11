#!/usr/bin/env python3
"""Create a material-assigned GLB preview from the supplied Sonata OBJ.

The source ZIP is read-only. Only the Toyo tire image is assigned as a source
texture; body paint, rim metal and cabin finish are provisional materials.
"""
import io, json, zipfile
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image, ImageDraw

SRC = Path("source/Hyundai Sonata 2024 (1).zip")
OUT = Path("build/sonata-material-preview")
SCALE = 16.0 / 1000.0
PARTS = {
    "desirefx_me_027": ("body_shell", "body"),
    "desirefx_me_054": ("cabin_candidate", "cabin"),
    "desirefx_me_028": ("rim_front_left", "rim"),
    "desirefx_me_031": ("rim_front_right", "rim"),
    "desirefx_me_041": ("rim_rear_left", "rim"),
    "desirefx_me_045": ("rim_rear_right", "rim"),
    "desirefx_me_029": ("tire_front_left", "tire"),
    "desirefx_me_033": ("tire_front_right", "tire"),
    "desirefx_me_043": ("tire_rear_left", "tire"),
    "desirefx_me_047": ("tire_rear_right", "tire"),
    # Isolated inspection suggests these two coincident oval/H-shaped meshes
    # are the factory emblem layers; keep as candidates until shaded view confirms.
    "desirefx_me_058": ("hyundai_emblem_outer_candidate", "emblem"),
    "desirefx_me_059": ("hyundai_emblem_mark_candidate", "emblem"),
    # Front/rear fascia and lighting candidates identified from their broad,
    # vehicle-width geometry. They remain separate so placement can be checked.
    "desirefx_me_036": ("fascia_candidate_036", "trim"),
    "desirefx_me_060": ("fascia_candidate_060", "trim"),
    "desirefx_me_061": ("fascia_candidate_061", "trim"),
    "desirefx_me_065": ("lamp_trim_candidate_065", "lamp"),
}

def make_material(kind, tire_texture):
    if kind == "tire":
        # The supplied Toyo image is sidewall artwork, not a full tread map.
        # Avoid stretching it over the whole tire; use neutral rubber instead.
        return trimesh.visual.material.PBRMaterial(
            name="Neutral dark tire rubber (sidewall texture not stretched)",
            baseColorFactor=[28, 30, 32, 255],
            metallicFactor=0.0,
            roughnessFactor=0.96,
        )
    if kind == "emblem":
        return trimesh.visual.material.PBRMaterial(
            name="Provisional chrome Hyundai emblem candidate",
            baseColorFactor=[205, 211, 216, 255],
            metallicFactor=0.92,
            roughnessFactor=0.22,
        )
    if kind == "trim":
        return trimesh.visual.material.PBRMaterial(
            name="Provisional dark fascia trim",
            baseColorFactor=[35, 39, 43, 255],
            metallicFactor=0.18,
            roughnessFactor=0.62,
        )
    if kind == "lamp":
        return trimesh.visual.material.PBRMaterial(
            name="Provisional clear lamp lens",
            baseColorFactor=[205, 220, 228, 255],
            metallicFactor=0.12,
            roughnessFactor=0.18,
            alphaMode="BLEND",
        )
    if kind == "rim":
        return trimesh.visual.material.PBRMaterial(
            name="Provisional metallic rim",
            baseColorFactor=[170, 178, 185, 255],
            metallicFactor=0.88,
            roughnessFactor=0.28,
        )
    if kind == "cabin":
        return trimesh.visual.material.PBRMaterial(
            name="Provisional dark cabin",
            baseColorFactor=[38, 42, 45, 255],
            metallicFactor=0.05,
            roughnessFactor=0.82,
        )
    return trimesh.visual.material.PBRMaterial(
        name="Provisional silver body paint",
        baseColorFactor=[160, 174, 184, 255],
        metallicFactor=0.72,
        roughnessFactor=0.24,
    )

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(SRC) as archive:
        obj_name = next(n for n in archive.namelist() if n.lower().endswith(".obj"))
        tire_name = next((n for n in archive.namelist()
                          if Path(n).name.lower() == "toyo_proxes_ct01.jpg"), None)
        if not tire_name:
            raise RuntimeError("Toyo_Proxes_CT01.jpg not found in source archive")
        tire_texture = Image.open(io.BytesIO(archive.read(tire_name))).convert("RGBA")
        vertices, uv_coords, groups = [], [], {}
        current = None
        for raw in archive.open(obj_name):
            line = raw.decode("utf-8", "replace").strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("v "):
                p = line.split()
                vertices.append([float(p[1]), float(p[2]), float(p[3])])
            elif line.startswith("vt "):
                p = line.split()
                uv_coords.append([float(p[1]), float(p[2])])
            elif line.startswith(("o ", "g ")):
                current = line[2:].strip()
            elif line.startswith("f ") and current in PARTS:
                groups.setdefault(current, []).append(line.split()[1:])

    V = np.asarray(vertices, dtype=np.float64)
    UV = np.asarray(uv_coords, dtype=np.float64)
    # One shared transform for every part. Never center wheels/cabin/body separately:
    # their source-space offsets define the actual vehicle assembly.
    global_min = V.min(axis=0)
    global_max = V.max(axis=0)
    global_center_x = (global_min[0] + global_max[0]) / 2.0
    global_center_z = (global_min[2] + global_max[2]) / 2.0
    global_bottom_y = global_min[1]
    scene = trimesh.Scene()
    rows = []
    for group, polygons in groups.items():
        name, kind = PARTS[group]
        lookup, out_v, out_uv, faces = {}, [], [], []
        missing = 0
        for polygon in polygons:
            corner_ids = []
            for token in polygon:
                bits = token.split("/")
                vi = int(bits[0]); vi = vi - 1 if vi > 0 else len(V) + vi
                ti = None
                if len(bits) > 1 and bits[1]:
                    ti = int(bits[1]); ti = ti - 1 if ti > 0 else len(UV) + ti
                if ti is None or not 0 <= ti < len(UV):
                    missing += 1
                    ti = -1
                key = (vi, ti)
                if key not in lookup:
                    lookup[key] = len(out_v)
                    out_v.append(V[vi])
                    out_uv.append(UV[ti] if ti >= 0 else [0.0, 0.0])
                corner_ids.append(lookup[key])
            for i in range(1, len(corner_ids) - 1):
                faces.append([corner_ids[0], corner_ids[i], corner_ids[i + 1]])
        if not faces:
            continue
        vv = np.asarray(out_v, dtype=np.float64)
        # Apply the same origin and scale to all meshes to preserve their relative positions.
        vv[:, 0] = (vv[:, 0] - global_center_x) * SCALE
        vv[:, 1] = (vv[:, 1] - global_bottom_y) * SCALE
        vv[:, 2] = (vv[:, 2] - global_center_z) * SCALE
        part_bounds = np.array([vv.min(axis=0), vv.max(axis=0)])
        mesh = trimesh.Trimesh(vertices=vv, faces=np.asarray(faces), process=False)
        mesh.visual = trimesh.visual.texture.TextureVisuals(
            uv=np.asarray(out_uv, dtype=np.float32),
            material=make_material(kind, tire_texture),
        )
        scene.add_geometry(mesh, geom_name=name, node_name=name)
        rows.append({
            "source_group": group, "part": name, "material": kind,
            "source_faces": len(polygons), "export_triangles": len(faces),
            "missing_uv_corners": missing, "uv_preserved": missing == 0,
            "world_bounds_minecraft_units": part_bounds.round(4).tolist(),
            "texture": None,
            "source_texture_reference_only": tire_name if kind == "tire" else None,
        })

    glb = scene.export(file_type="glb")
    (OUT / "sonata-material-preview.glb").write_bytes(glb)

    # A source texture/UV audit image, not a render of the car.
    fig = Image.new("RGB", (1200, 760), (245, 245, 245))
    tex = tire_texture.convert("RGB")
    tex.thumbnail((620, 620))
    fig.paste(tex, (20, 70))
    draw = ImageDraw.Draw(fig)
    draw.text((20, 25), "Toyo Proxes CT01 source texture", fill=(0, 0, 0))
    draw.text((680, 25), "Tire UV coordinates (all four tires)", fill=(0, 0, 0))
    # Plot UV points into the right-hand panel; values outside 0..1 are retained and shown.
    all_uv = []
    for group, polygons in groups.items():
        if PARTS[group][1] != "tire":
            continue
        for polygon in polygons[::5]:
            for token in polygon:
                bits = token.split("/")
                if len(bits) > 1 and bits[1]:
                    ti = int(bits[1]); ti = ti - 1 if ti > 0 else len(UV) + ti
                    if 0 <= ti < len(UV):
                        all_uv.append(UV[ti])
    if all_uv:
        pts = np.asarray(all_uv)
        lo = np.minimum(pts.min(axis=0), [0, 0])
        hi = np.maximum(pts.max(axis=0), [1, 1])
        span = np.maximum(hi - lo, 1e-6)
        for u, v in pts:
            x = 690 + int((u - lo[0]) / span[0] * 480)
            y = 700 - int((v - lo[1]) / span[1] * 620)
            draw.ellipse((x-1, y-1, x+1, y+1), fill=(20, 95, 160))
        draw.rectangle((690, 80, 1170, 700), outline=(0, 0, 0), width=2)
        draw.text((690, 715), f"U range {lo[0]:.3f}..{hi[0]:.3f} | V range {lo[1]:.3f}..{hi[1]:.3f}", fill=(0, 0, 0))
    fig.save(OUT / "tire-texture-uv-audit.png")

    report = {
        "source_obj": obj_name, "source_tire_texture": tire_name,
        "parts": rows, "part_count": len(rows),
        "total_triangles": sum(x["export_triangles"] for x in rows),
        "uv_complete_parts": sum(x["uv_preserved"] for x in rows),
        "glb_bytes": len(glb),
        "coordinate_transform": {
            "shared_global_bounds_source": [global_min.tolist(), global_max.tolist()],
            "shared_origin_source": [global_center_x, global_bottom_y, global_center_z],
            "scale": SCALE,
            "relative_part_positions_preserved": True
        },
        "limitations": [
            "Toyo sidewall artwork is deliberately not stretched over the whole tire; tires use neutral rubber until sidewall UVs are mapped correctly.",
            "Groups 058 and 059 are provisional Hyundai emblem candidates based on coincident oval/mark-like geometry; confirm in shaded view before final placement.",
            "Groups 036, 060, 061 and 065 are fascia/lamp candidates kept separate for visual identification.",
            "Body paint, rim finish and cabin finish are provisional material colors.",
            "This is a GLB inspection artifact, not a Bedrock addon.",
            "The original source ZIP is read-only."
        ]
    }
    (OUT / "sonata-material-preview-report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
