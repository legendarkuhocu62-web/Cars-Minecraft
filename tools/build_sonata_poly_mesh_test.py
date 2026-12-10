#!/usr/bin/env python3
"""Build a smooth-mesh Bedrock entity experiment from the supplied Sonata OBJ.

This deliberately tests the legacy poly_mesh path instead of voxelizing the car.
It is an import/compatibility experiment, not yet a drivable vehicle.
"""
from __future__ import annotations
import json, zipfile, io, uuid
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image

SOURCE = Path("source/Hyundai Sonata 2024 (1).zip")
OUT = Path("build/sonata-poly-mesh-test")
TARGET_FACES = 24000
SCALE = 16.0 / 1000.0

def load_obj():
    with zipfile.ZipFile(SOURCE) as zf:
        name = next(n for n in zf.namelist() if n.lower().endswith(".obj"))
        raw = zf.read(name)
    scene = trimesh.load(io.BytesIO(raw), file_type="obj", force="scene", process=False)
    parts = []
    if isinstance(scene, trimesh.Scene):
        for node in scene.graph.nodes_geometry:
            transform, geom_name = scene.graph[node]
            m = scene.geometry[geom_name].copy()
            m.apply_transform(transform)
            if len(m.faces):
                parts.append(m)
    elif isinstance(scene, trimesh.Trimesh):
        parts = [scene]
    if not parts:
        raise RuntimeError("OBJ import produced no meshes")
    return trimesh.util.concatenate(parts)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    mesh = load_obj()
    original_faces = len(mesh.faces)
    if original_faces > TARGET_FACES:
        mesh = mesh.simplify_quadric_decimation(face_count=TARGET_FACES)
    mesh.remove_unreferenced_vertices()
    mesh.fix_normals()
    bounds = mesh.bounds
    mid = (bounds[0] + bounds[1]) / 2
    floor = bounds[0, 1]
    # Source OBJ is millimeter-scaled. Keep its long axis along X and vertical Y.
    vertices = mesh.vertices.copy()
    vertices[:, 0] = (vertices[:, 0] - mid[0]) * SCALE
    vertices[:, 1] = (vertices[:, 1] - floor) * SCALE
    vertices[:, 2] = (vertices[:, 2] - mid[2]) * SCALE
    normals = mesh.vertex_normals.copy()
    faces = mesh.faces.astype(int)
    # The poly_mesh schema indexes position/normal/UV per face corner.
    # A neutral placeholder UV is used for this geometry compatibility test;
    # texture atlas mapping is a separate follow-up step.
    polys = [[[int(v), int(v), int(v)] for v in face] for face in faces]
    poly_mesh = {
        "normalized_uvs": True,
        "positions": np.round(vertices, 5).tolist(),
        "normals": np.round(normals, 5).tolist(),
        "uvs": [[0.0, 0.0] for _ in vertices],
        "polys": polys
    }
    extent = (bounds[1] - bounds[0]) * SCALE
    geo = {
        "format_version": "1.12.0",
        "minecraft:geometry": [{
            "description": {
                "identifier": "geometry.sonata_2024.polytest",
                "texture_width": 64, "texture_height": 64,
                "visible_bounds_width": 8.0, "visible_bounds_height": 4.0,
                "visible_bounds_offset": [0, 1.0, 0]
            },
            "bones": [{
                "name": "root", "pivot": [0, 0, 0],
                "poly_mesh": {"body": poly_mesh}
            }]
        }]
    }
    rp = OUT / "resource_pack"
    bp = OUT / "behavior_pack"
    (rp / "models/entity").mkdir(parents=True, exist_ok=True)
    (rp / "entity").mkdir(parents=True, exist_ok=True)
    (rp / "textures/entity").mkdir(parents=True, exist_ok=True)
    (bp / "entities").mkdir(parents=True, exist_ok=True)
    (rp / "models/entity/sonata.geo.json").write_text(json.dumps(geo, separators=(",", ":")))
    Image.new("RGBA", (64, 64), (110, 125, 140, 255)).save(rp / "textures/entity/sonata.png")
    rp_uuid, rp_module, bp_uuid, bp_module = [str(uuid.uuid4()) for _ in range(4)]
    rp_manifest = {
      "format_version": 2, "header": {"name": "Sonata Poly Mesh Test RP", "description": "Smooth geometry compatibility test", "uuid": rp_uuid, "version": [1,0,0], "min_engine_version": [1,21,0]},
      "modules": [{"type":"resources","uuid":rp_module,"version":[1,0,0]}]
    }
    bp_manifest = {
      "format_version": 2, "header": {"name": "Sonata Poly Mesh Test BP", "description": "Spawnable test entity", "uuid": bp_uuid, "version": [1,0,0], "min_engine_version": [1,21,0]},
      "modules": [{"type":"data","uuid":bp_module,"version":[1,0,0]}],
      "dependencies": [{"uuid":rp_uuid,"version":[1,0,0]}]
    }
    (rp / "manifest.json").write_text(json.dumps(rp_manifest, indent=2))
    (bp / "manifest.json").write_text(json.dumps(bp_manifest, indent=2))
    client = {
      "format_version": "1.10.0",
      "minecraft:client_entity": {
        "description": {
          "identifier": "cars:sonata_2024",
          "materials": {"default":"entity_alphatest"},
          "textures": {"default":"textures/entity/sonata"},
          "geometry": {"default":"geometry.sonata_2024.polytest"},
          "render_controllers": ["controller.render.default"]
        }
      }
    }
    (rp / "entity/sonata.entity.json").write_text(json.dumps(client, indent=2))
    entity = {
      "format_version": "1.20.80",
      "minecraft:entity": {
        "description": {"identifier":"cars:sonata_2024","is_spawnable":True,"is_summonable":True,"is_experimental":False},
        "components": {
          "minecraft:type_family":{"family":["sonata","vehicle"]},
          "minecraft:health":{"value":40,"max":40},
          "minecraft:collision_box":{"width":2.2,"height":1.5},
          "minecraft:physics":{"has_gravity":True,"has_collision":True},
          "minecraft:pushable":{"is_pushable":False,"is_pushable_by_piston":False},
          "minecraft:rideable":{"seat_count":1,"family_types":["player"],"seats":{"position":[0,1.0,0]}}
        }
      }
    }
    (bp / "entities/sonata.entity.json").write_text(json.dumps(entity, indent=2))
    (OUT / "poly-mesh-report.json").write_text(json.dumps({
      "source_faces":original_faces,"export_faces":len(faces),"vertices":len(vertices),
      "dimensions_blocks":np.round(extent,3).tolist(),
      "geometry_method":"Bedrock poly_mesh (deprecated compatibility experiment)",
      "texture":"temporary solid-color placeholder",
      "status":"Generated; must be imported into Minecraft 1.21.2.02 to verify rendering."
    }, indent=2))
    # .mcaddon is a ZIP containing the two pack archives.
    with zipfile.ZipFile(OUT / "Sonata-PolyMesh-Test.mcaddon", "w", zipfile.ZIP_DEFLATED) as addon:
      for pack, arcname in [(rp, "Sonata-PolyMesh-Test-RP.mcpack"), (bp, "Sonata-PolyMesh-Test-BP.mcpack")]:
        temp = io.BytesIO()
        with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as pz:
          for f in pack.rglob("*"):
            if f.is_file(): pz.write(f, f.relative_to(pack).as_posix())
        addon.writestr(arcname, temp.getvalue())
    print((OUT / "poly-mesh-report.json").read_text())

if __name__ == "__main__":
    main()
