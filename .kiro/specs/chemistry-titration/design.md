# Design Document

**Feature:** Chemistry — acid–base titration (`chem.titration`, screens `C1`, `D2`)

## Chemistry & Instrument Model (`apps/web/src/labs/chemistry-titration/TitrationLab.tsx`)
- Computes instantaneous flask pH from moles of strong acid (HCl, seeded hidden concentration) added to $25.0\text{ cm}^3$ of $0.100\text{ mol dm}^{-3}$ NaOH and total solution volume.
- Burette tap offers four states (`Closed`, `Dropwise` $0.05\text{ cm}^3/\text{s}$, `Slow` $0.35\text{ cm}^3/\text{s}$, `Fast` $1.4\text{ cm}^3/\text{s}$) with animated falling drops, magnified meniscus loupe, and readings quantized to $0.05\text{ cm}^3$.
- Supports **Phenolphthalein** (pink above pH 8.2 → colourless) and **Methyl Orange** (yellow > 4.4, orange 3.1–4.4, red < 3.1), plus unswirled local colour streaks and overshoot warnings past $V_e + 0.10\text{ cm}^3$.

## Safety Gate, Table & Config
- **Pre-lab safety (`C1` in `apps/web/src/routes/PrelabScreens.tsx`):** Requires PPE checkboxes (lab coat, goggles, gloves), hazard acknowledgment, and readiness quick-check questions before unlocking entry.
- **Titration table:** Labels the first reading as `Rough`, tracks accurate trials, detects concordant titres within $0.10\text{ cm}^3$, computes concordant mean, and plots live pH curve in practice mode.
- **Experiment config & fixtures:** `packages/experiments/chem.titration/v1.json` and `packages/marking-fixtures/fixtures/titration-concordant.json`.
