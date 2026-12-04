# Implementation Tasks

- [x] 1. Implement `OhmsLawLab` (`apps/web/src/labs/electronics-ohms-law/OhmsLawLab.tsx`) with interactive schematic builder, BFS closed-loop solver, rheostat control, plug key heating + 7 °C warning, and selectable-range analogue meters with zero-error calibration (_Req 1.1–1.5_)
- [x] 2. Add readings table (auto + manual points, per-row delete) and live `V vs I` / `I vs V` best-fit slope plot (_Req 1.6_)
- [x] 3. Add 6 curated analogous Electronics Sandbox Demos (`ELECTRONICS_DEMO_PRESETS`), deterministic Vix wiring (`run_demo_step`), and graph walkthrough handoff (`sandboxDemoBridge.ts`)
- [x] 4. Add schema-validated config (`packages/experiments/elec.ohms-law/v1.json`) and marking fixture (`packages/marking-fixtures/fixtures/ohms-law-perfect.json`)
