# Bedrock geometry implementation decision

## Compatibility finding

The source OBJ contains approximately 1.79 million faces across 76 named mesh groups. It cannot be copied directly into a Bedrock entity model.

The Bedrock geometry schema documents `poly_mesh`, but Microsoft's current geometry validation rules report it as a restricted feature that may not be available on all platforms. The newer schema documentation also marks it deprecated. Therefore this project will not rely on `poly_mesh` for the distributable addon.

References:
- Microsoft Learn — Geometry Format Validation Rules: https://learn.microsoft.com/en-us/minecraft/creator/reference/content/mctoolsvalreference/geofmt?view=minecraft-bedrock-stable
- Microsoft Learn — Geometry v1.21.0: https://learn.microsoft.com/en-us/minecraft/creator/reference/content/visualreference/geometry.v1.21.0?view=minecraft-bedrock-stable
- Mojang bedrock-schemas — Geometry type definitions: https://github.com/Mojang/bedrock-schemas/blob/main/types/rp/models/Geometry.d.ts

## Planned route

1. Keep the uploaded OBJ/FBX/MAX archive immutable as the master source.
2. Use the measured wheel groups and pivots as the first animated assembly.
3. Build a Bedrock-compatible cube-based representation for the static body and separate moving panels. Preserve major contours and proportions first; then refine surface detail and texture mapping.
4. Keep doors, hood, trunk and wheels on separate bones so their animations do not require changing the source mesh.
5. Run JSON/schema validation and package validation in GitHub Actions before producing an installable `.mcaddon`.
6. Test the package in the requested Bedrock version before calling it playable.

## Important limitation

A cube-based Bedrock model is not a lossless import of a high-poly OBJ. The visual conversion quality must be measured and reviewed. No promise of a perfect 1:1 mesh conversion is made until a real preview and in-game test confirm it.
