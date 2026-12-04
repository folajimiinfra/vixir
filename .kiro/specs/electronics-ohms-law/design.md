# Design Document

**Feature:** Electronics — verifying Ohm's law (`elec.ohms-law`, screen `D6`)

## Circuit Engine & Interactive Schematic (`apps/web/src/labs/electronics-ohms-law/OhmsLawLab.tsx`)
- **Graph connectivity & solver:** `isBatteryLoopClosed(nodes, wires)` runs BFS from `battery:a` to `battery:b` (treating high-impedance voltmeters and capacitors as open branches) to validate a real closed loop before current flows. Computes total series/parallel equivalent resistance, diode/LED forward voltage drops, internal resistance, rheostat resistance, and temperature-dependent Wire X resistance $R(T) = R_0(1 + \alpha \Delta T)$.
- **Thermal & meter realism:** Closing plug key `K` animates electron/conventional current dots and heats Wire X, displaying an overheating warning when $\Delta T \ge 7\,^\circ\text{C}$. Analogue ammeter and voltmeter dials support selectable ranges, zero-error calibration, and full-scale overflow warnings.
- **Interactive CAD canvas:** Draggable components on an infinite dot-grid canvas with orthogonal terminal wiring, auto-pan near edges, fit-to-circuit centering, right-click context menu, extra components (`resistor`, `led`, `diode`, `capacitor`), readings table with per-row delete, and live `V vs I` slope plot.
- **Multi-demo Vix Tutorial Sandbox:** Includes 6 curated analogous circuit presets (`ohms_10ohm_analog`, `series_resistors`, `parallel_resistors`, `led_current_limiter`, `diode_forward_bias`, `rc_branch`), step-by-step narrated `run_demo_step` trials, and full graph walkthrough handoff via `sandboxDemoBridge.ts`.
- **Experiment config & fixtures:** `packages/experiments/elec.ohms-law/v1.json` and `packages/marking-fixtures/fixtures/ohms-law-perfect.json`.
