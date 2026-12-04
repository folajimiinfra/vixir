# Design Document

**Feature:** Biology — the journey of food (`D3`)

## Interactive Model (`apps/web/src/labs/biology-digestion/DigestionLab.tsx`)
- Renders an anatomical digestive-tract SVG with six ordered stages (`Mouth`, `Oesophagus`, `Stomach`, `Small intestine`, `Large intestine`, `Rectum & anus`) and an animated food bolus travelling along the tract.
- Supports food selection (**Bread / starch**, **Beans / protein**, **Groundnut oil / fat**) filtering stage-level enzyme cards (salivary amylase, pepsin, pancreatic amylase/trypsin/lipase, bile emulsification) with substrate, product, pH range, and mechanical action (peristalsis, churning).
- Displays a magnified intestinal villus inset during small-intestine transit (capillary vs lacteal absorption), playback controls (`Play/Pause`, `Restart`, `×1/×2/×4`, jump-to-organ), stage "check yourself" questions, and `prefers-reduced-motion` step fallback.
- **Release scope note:** Implemented and unit-tested alongside `DissectionLab` (`D4`) and `BodySystemsLab` (`D5`), currently gated behind "Coming soon" in top-level navigation while Physics, Chemistry, Electronics, and Engineering lead the release.
