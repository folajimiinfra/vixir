# Design Document

**Feature:** Engineering — deflection of a simply supported beam (`eng.beam`, screen `D7`)

## 3D Projection & Mechanics (`apps/web/src/labs/engineering-beam/BeamLab.tsx`)
- Computes mid-span deflection from Euler–Bernoulli beam theory $\delta = \frac{W L^3}{48 E I}$ across three selectable beam materials (**Mild steel** 200 GPa, **Brass** 100 GPa, **Aluminium** 70 GPa) and three knife-edge spans (`0.600 m`, `0.800 m`, `1.000 m`), rendering a visibly magnified elastic deflection curve (labelled as magnified).
- **360° 3D Orbit & Elevation Views:** Supports interactive isometric 3D projection (azimuth/elevation orbit) and front-elevation view showing knife edges, frame, beam, load hanger, 100 g slotted masses, magnetic stand, and dial gauge.
- **Dial gauge realism:** Models zero-offset error when the bezel is not zeroed with an empty hanger, plunger stiction cleared by tapping the bench gently, loading vs. unloading hysteresis, mean deflection per load, and a live $\delta$ against $W$ slope preview.
- **Vix Tutorial Sandbox & Companion CAD Lab:** Supports step-by-step narrated Aluminium (`0.800 m`) sandbox trials (`run_demo_step`) with full graph walkthrough handoff, paired in Engineering with the 30° **Isometric Drawing Studio** (`apps/web/src/labs/engineering-isometric/IsometricDrawingLab.tsx`).
- **Experiment config & fixtures:** `packages/experiments/eng.beam/v1.json` and `packages/marking-fixtures/fixtures/beam-deflection-perfect.json`.
