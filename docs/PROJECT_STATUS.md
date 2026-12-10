# Hyundai Sonata 2024 — Minecraft Bedrock Add-on

## Target
- Minecraft Bedrock 1.21.2.02 (Android)
- Preserve the supplied Hyundai Sonata 2024 model as the source asset.
- Target a realistic, drivable vehicle with mobile steering, throttle and brake controls.
- Required interactions: enter/exit, headlights, four doors, hood and trunk.

## Current status
- GitHub repository access verified for the connected integration.
- Repository was empty apart from its initial README when work began.
- The source model still needs to be available to the build pipeline before conversion and packaging can be completed.
- No `.mcaddon` has been built or tested yet.

## Important
The model must be inspected and mapped before vehicle parts are assigned. Do not assume mesh names correspond to doors, hood, trunk, wheels or lights. A successful CI run is not proof that the add-on works in Minecraft; the resulting pack must also be tested in-game.