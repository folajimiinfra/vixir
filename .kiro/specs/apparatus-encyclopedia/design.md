# Design Document

**Feature:** Apparatus encyclopedia (`B5`)

## Architecture & Data Model
- **Catalog module:** `apps/web/src/routes/apparatusCatalog.ts` exports `APPARATUS_CATALOG` (123 instruments across Physics, Chemistry, Biology, Electronics, and Engineering) with structured fields: `id`, `name`, `lab`, `category`, `svgPath`, `specs`, `parts` (labelled callouts), `handlingSteps`, `examMistakes`, `realLabRecognition`, and `relatedLabRoute`.
- **Offline SVG assets:** Isometric/schematic instrument SVGs live under `apps/web/public/apparatus/` (`retort-stand.svg`, `burette.svg`, `conical-flask.svg`, `beaker.svg`, `volumetric-pipette.svg`, `metre-rule.svg`, `voltmeter.svg`, `rheostat.svg`, `dial-gauge.svg`, `vernier-caliper.svg`, etc.) plus `index.json` so they cache cleanly with the PWA service worker.

## UI & Interaction (`ApparatusEncyclopediaScreen` in `apps/web/src/routes/StudentScreens.tsx`)
- Discipline filter tabs (All + per-discipline) and debounced keyword search over name, category, and specs.
- Paginated grid cards linking into a 3-tab detail view: **Overview & Specs**, **Anatomy & Parts**, and **Handling & Exam Tips**, with a direct deep link to open a practical using that instrument.
- Tagged with `data-vix-part="nav-encyclopedia"` and `data-vix-part="site-main"` so Vix can explain any instrument on screen or guide students straight to its lab.
