# Implementation Tasks

- [x] 1. Implement `BeamLab` (`apps/web/src/labs/engineering-beam/BeamLab.tsx`) with isometric 3D orbit + front-elevation views, material selector (mild steel, brass, aluminium), span selector (0.6 / 0.8 / 1.0 m), and magnified deflection curve (_Req 1.1–1.3_)
- [x] 2. Implement $\delta = W L^3 / (48 E I)$ mechanics, dial gauge zeroing, plunger stiction + bench tap, loading/unloading hysteresis table with mean deflection, and live `δ vs W` slope preview (_Req 2.1–2.5_)
- [x] 3. Wire Vix Aluminium-beam Tutorial Sandbox (`run_demo_step`) and graph walkthrough handoff (`sandboxDemoBridge.ts`), plus companion 30° `IsometricDrawingLab` (`/lab/engineering/isometric`)
- [x] 4. Add schema-validated config (`packages/experiments/eng.beam/v1.json`) and marking fixture (`packages/marking-fixtures/fixtures/beam-deflection-perfect.json`)
