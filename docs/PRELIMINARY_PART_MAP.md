# Hyundai Sonata 2024 — preliminary object map

Source: `source/Hyundai Sonata 2024 (1).zip` (kept unchanged). This map is based on isolated OBJ object thumbnails and per-object bounding boxes. Names are provisional where visual evidence is insufficient.

## High-confidence groups

| OBJ group | Likely component | Evidence |
|---|---|---|
| `desirefx_me_027` | Main exterior body shell | Largest continuous car-shaped shell; spans nearly the full vehicle length, width and height |
| `desirefx_me_029`, `033`, `043`, `047` | Four tires | Four equal circular bounds at the four wheel positions |
| `desirefx_me_028`, `031`, `041`, `045` | Four wheel/rim assemblies | Four equal circular parts concentric with the tire positions |
| `desirefx_me_003`, `009`, `015`, `021` | Repeated circular brake/wheel inner details | Four equal circular meshes at wheel positions; exact subcomponent needs 3D inspection |
| `desirefx_me_032`, `035`, `042`, `046` | Repeated wheel-face details | Four matching shallow circular meshes at wheel positions |

## Not yet assigned

Groups `004–026` and `036–081` include many small repeated or elongated parts, glass-like surfaces and interior/exterior details. The current side-view thumbnails are not sufficient to reliably label door panels, hood, trunk, lights, mirrors or glass. These must be checked in 3D before assigning pivots or animation bones.

## Important implementation notes

- The source contains 1,786,580 faces across 76 OBJ groups. A Bedrock-ready model will need a separate optimized copy; the original archive remains untouched.
- The OBJ material file has only generic material entries and does not automatically map the nine supplied texture images. Texture assignment still needs inspection.
- No door/hood/trunk animation has been implemented yet. Do not treat any guessed group mapping as a finished movable part.
- The next conversion stage should preserve the original source and produce a test export plus face-count/texture report before any in-game controls are added.
