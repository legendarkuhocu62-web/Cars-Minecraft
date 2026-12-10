# Hyundai Sonata 2024 — wheel pivot map

This document records only geometry-supported findings from the original OBJ archive. The source ZIP remains unchanged.

## Coordinate system inferred from the source mesh

- X: vehicle length axis.
- Y: vertical axis (overall model bounds approximately 37.7 to 1493.8).
- Z: vehicle width axis.
- Wheel rotation axis: Z.
- Dimensions are source OBJ units. The overall body length is approximately 4936.5 units; a practical Minecraft scale conversion must be selected later and applied consistently.

## Four wheel assemblies

The four large circular meshes have matching dimensions (approximately 660.1 × 660.1 × 237.9) and appear at four symmetric wheel locations. These are strong tire-mesh candidates.

| Position | Tire mesh group | Center / pivot candidate (X, Y, Z) |
|---|---|---|
| Front-left* | desirefx_me_029 | (-464.6, 367.7, 1024.4) |
| Front-right* | desirefx_me_043 | (-464.6, 367.7, 2657.6) |
| Rear-left* | desirefx_me_033 | (-3305.9, 367.7, 1024.4) |
| Rear-right* | desirefx_me_047 | (-3305.9, 367.7, 2657.6) |

*Front/rear and left/right labels are provisional until the vehicle's longitudinal orientation is confirmed from the rendered full model. The coordinates and symmetry are directly measured.

Matching circular rim candidates:

- desirefx_me_028 at (-464.5, 367.9, 1016.0)
- desirefx_me_041 at (-464.5, 367.9, 2666.0)
- desirefx_me_031 at (-3305.8, 367.9, 1016.0)
- desirefx_me_045 at (-3305.8, 367.9, 2666.0)

The wheel/rim centers differ slightly in Y and Z, so the final pivot should be established from the combined assembly rather than copied blindly from one mesh.

## Unassigned wheel-area details

Groups desirefx_me_003, _009, _015 and _021 are four matching circular parts (about 317.5 × 317.5 × 55.4) located near the wheel assemblies. Their function is not yet confirmed; do not label them as brake discs without a material/visual check.

## Next conversion requirements

1. Confirm the vehicle's front direction.
2. Combine each tire, rim and associated wheel-area details into a wheel bone or equivalent animated part.
3. Place each pivot on the wheel axle (Z axis).
4. Test rotation and suspension clearance in a small Bedrock test scene before attaching the full body.
5. Preserve the source ZIP as read-only.
