# Hyundai Sonata 2024 — preliminary object/material map

This map is based on the untouched OBJ inside `source/Hyundai Sonata 2024 (1).zip`, the per-object bounds/UV audit, and the isolated object renders. It is a working identification guide, not a claim that every panel has already been separated for animation.

## Confirmed source structure

- 76 named OBJ groups.
- 1,829,393 positions, 320,410 UV coordinates and 1,786,580 faces.
- UV coordinates are present on 63 groups; 13 groups have no UV coordinates.
- Overall UV-corner coverage: 85.626%.
- The OBJ uses only three generic `wire_*` material labels. Its MTL does not link the supplied image files to named vehicle materials.
- The FBX export contains one material and does not embed the supplied texture images.

## Confirmed wheel groups

| Group | Identification | Evidence |
|---|---|---|
| `desirefx_me_029`, `033`, `043`, `047` | Four tire meshes | Four matching circular meshes at the four wheel centers; each is about 660 × 660 × 238 source units |
| `desirefx_me_028`, `031`, `041`, `045` | Four rim meshes | Four matching circular meshes inside the tire positions; each is about 511 × 511 × 246 source units |
| `desirefx_me_003`, `009`, `015`, `021` | Repeated wheel-inner components | Four matching discs at wheel centers; exact brake/hub role still needs visual confirmation |
| `desirefx_me_004`, `006`, `007`, `010`, `012`, `013`, `016`, `018`, `019`, `022`, `024`, `025` | Additional repeated wheel-area components | Their bounds repeat at the four wheel centers; no UV coordinates |

## Other important groups

- `desirefx_me_027` is the dominant full-length body/shell group by its bounds (about 4.94 m long in source scale). It has UV coordinates.
- `desirefx_me_054` is a large, complex interior/body-related group. The isolated projection shows substantial cabin geometry; do not merge it into the exterior paint material without a closer material pass.
- `desirefx_me_062` has no UV coordinates and spans almost the full vehicle width near the roof height. Its exact visual role is not yet confirmed; keep it on a neutral fallback material until isolated inspection.
- Groups `desirefx_me_058` and `059` are small repeated oval components near the upper/front region; their precise role is not yet confirmed.

## Newly isolated exterior candidates (11 Dec 2026)

- `desirefx_me_058` and `desirefx_me_059` occupy the same small area at the front end of the body bounds and have matching oval/inner-mark geometry. They are plausible layers of the Hyundai front badge, but must be confirmed in a shaded assembled view before calling them a confirmed logo.
- `desirefx_me_036`, `060`, and `061` are broad components grouped at the same end of the car as the emblem candidates; retained as separate fascia candidates.
- `desirefx_me_065` is a long, narrow light/trim candidate at the opposite end. Exact lamp assignment is not yet confirmed.
- The latest preview exports 16 groups with 1,082,280 triangles and complete UVs on all 16. The tire texture is no longer stretched over the entire tire; tires use neutral dark rubber until a correct sidewall-only mapping is established.
- The rear Hyundai emblem and SONATA lettering have not yet been positively identified as separate source groups.

## Texture files found in the source ZIP

- `Toyo_Proxes_CT01.jpg`: tire sidewall graphic; candidate for tire material only after UV inspection.
- `number.jpg` and `unnamed.jpg`: number-plate artwork; do not apply globally.
- `normal.jpg`, `bump.jpg`, `specular.jpg`: surface-property maps, not color/albedo textures.
- `diffuse.jpg`: pale, nearly monochrome swirl texture; not a finished Hyundai paint color.
- `Scratches.jpg` and `ottone_big_s.jpg`: grunge/scratch maps; use only as subtle surface detail if their intended mapping is confirmed.

## Implementation order

1. Preserve the OBJ's per-corner UV indices and per-group boundaries in the conversion path.
2. Give the four tire groups and four rim groups separate materials.
3. Keep the body shell, glass, lamps and cabin on distinct material assignments; do not stretch the tire or grunge images across the whole car.
4. For groups with no UVs, use a generated procedural/material color or create UVs during a controlled mesh-processing step.
5. Only after the visual model is stable, split confirmed doors, hood and trunk into independently movable entity bones. Current group names alone do not prove panel boundaries.

## Important limitation

The current poly-mesh experiment deliberately uses placeholder UV coordinates and a single temporary color. It is only a geometry-format compatibility test. This map does not claim that a finished textured Bedrock addon exists yet.


## Full assembly export — 11 Dec 2026

A full inspection GLB was exported from all 76 named OBJ groups using one shared coordinate transform, rather than selecting only the previous 16 groups.

- Exported groups: 76 / 76.
- Exported triangles: 3,570,408.
- UV-complete groups: 63.
- 13 groups have no UVs and therefore use fallback color treatment in this inspection export.
- Longitudinal body-shell length was measured from group `desirefx_me_027` as 4,936.3528 source units and normalized to 16 model units.
- Shared source origin: X center of the body shell, lowest Y across the source, and center Z of the full source bounds.
- This is a geometry-completeness inspection export. It does not prove that the rear fascia, front grille, Hyundai emblems, SONATA lettering, lamps, or panel seams are correctly identified or visually finished.
- It is not yet a Minecraft addon; animation, collision, driving controls, and Bedrock compatibility remain separate work.
