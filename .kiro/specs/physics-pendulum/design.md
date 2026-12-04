# Design Document

**Feature:** Physics — simple pendulum (`phy.pendulum.g`, screens `B4`, `C2`, `D1`)

## Physics & Determinism (`packages/sim-core`)
- `pendulumPeriod(L, g, theta0)` computes $T = 2\pi\sqrt{L/g}\cdot(1 + \theta_0^2/16)$ using seeded hidden local $g$ from `createRng(seed)`.
- `pendulumAngle(theta0, t, T, damping)` drives the `requestAnimationFrame` bob animation with gentle amplitude decay; changing length $L$ halts the swing and requires a new release.
- Instrument layer (`readScale`, `readStopwatch`) injects parallax offset when eye-level alignment is off and realistic reaction-time / resolution rounding on stopwatch readings.
- `linearFit` computes OLS slope, intercept, and $R^2$ for the live $T^2$ against $L$ preview and full `F1` analysis screen (`ResultsGraphScreen`).

## UI, Persistence & Vix Integration
- **Setup (`C2` in `apps/web/src/routes/PrelabScreens.tsx`):** Dependency-ordered assembly of retort stand, boss & clamp, split cork, string + bob, metre rule, plumb line, and stopwatch.
- **Workbench (`apps/web/src/labs/physics-pendulum/PendulumLab.tsx`):** Dark `#0B1220` `LabLayout` bench with length/angle controls, eye-level parallax toggle, manual stopwatch + oscillation counter, per-row delete, live `T² vs L` preview, and PostgreSQL `attempt_event` persistence via `useLabSessionStore`.
- **Vix Tutorial Sandbox:** `vix:bench-control` supports step-by-step narrated Mars-gravity trials (`g_demo = 3.72 m/s²`, `run_demo_step`) isolated from student readings, handing off to `/attempt/demo/results?sandbox=1` via `sandboxDemoBridge.ts`.
- **Experiment config & fixtures:** `packages/experiments/phy.pendulum.g/v1.json` and `packages/marking-fixtures/fixtures/pendulum-perfect.json`.
