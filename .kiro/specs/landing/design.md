# Design Document

**Feature:** Landing page (`A1`)

## Component Structure (`apps/web/src/routes/Landing.tsx`)
- Public route `/` (no authentication required) rendered inside `DesktopOnlyGate` and `ChromeRecommendedBanner`.
- **Hero:** Dark lab-accent header (`#0B1220`), headline, concise value proposition, primary CTA **Get started free** (`/auth`) and public sandbox CTA **Try the pendulum lab** (`/lab/physics/pendulum`, no login required), paired with an inline `requestAnimationFrame` SVG pendulum oscillating about fixed pivot `(168, 52)` that respects `prefers-reduced-motion`.
- **Sections:** The practical-access problem, 4-step practical workflow, active disciplines grid (Physics, Chemistry, Electronics, Engineering, with Biology marked "Coming soon"), target personas, offline PWA capability, and open-source MIT repository links. No pricing or paid plans anywhere.
- **Auth-aware header:** When an authenticated session is present (`useAuth`), displays the signed-in user badge and a direct **Dashboard** link (`/app`).
