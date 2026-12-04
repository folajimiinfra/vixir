# Design Document

**Feature:** Offline PWA and sync (`I1`, `I2`)

## Web App Shell & Caching
- **Web App Manifest:** `apps/web/public/manifest.webmanifest` linked from `apps/web/index.html` with `display: standalone`, theme colour `#0B1220`, and app icons.
- **Service Worker:** `apps/web/public/sw.js` registered on load in `apps/web/src/main.tsx` — caches the core app shell and static SVG apparatus/illustration assets (`cache-first` for immutable assets, `network-first` with cache fallback for navigations; bypasses `/api/` and `/vix/` live endpoints).
- **Client Persistence & Sync Indicator:** `useLabSessionStore` persists active readings locally in `localStorage` and synchronizes attempt events to PostgreSQL (`POST /api/v1/attempts/{id}/events`), surfacing `Saving...` / `Saved locally` / `Saved to DB` status indicators in the lab panel and sidebar.
- **Server Offline-Late Submission Support:** `SubmissionService` in `apps/api` accepts offline-recorded submissions whose client `submittedAt` precedes the assignment due date and flags late arrival for teacher review (verified by `OfflineLateSubmissionTest`).
