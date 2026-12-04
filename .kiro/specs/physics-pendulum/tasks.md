# Implementation Tasks

- [x] 1. Implement pure simulation & instrument models (`pendulumPeriod`, `pendulumAngle`, `readScale`, `readStopwatch`, `linearFit`) and `fast-check` property tests in `packages/sim-core` (_Req 2.1, Correctness properties_)
- [x] 2. Implement dependency-ordered `C2` apparatus assembly in `apps/web/src/routes/PrelabScreens.tsx` (_Req 1.1–1.3_)
- [x] 3. Implement `PendulumLab` (`apps/web/src/labs/physics-pendulum/PendulumLab.tsx`) with animated damped swing, small-angle (> 10°) & parallax warnings, manual stopwatch + oscillation counter, readings table with per-row delete, DB autosave, and live `T² vs L` graph (_Req 2–4_)
- [x] 4. Add schema-validated experiment config (`packages/experiments/phy.pendulum.g/v1.json`) and marking vector (`packages/marking-fixtures/fixtures/pendulum-perfect.json`)
- [x] 5. Wire Vix Mars-gravity Tutorial Sandbox (`run_demo_step`) and full graph walkthrough handoff (`sandboxDemoBridge.ts`)
