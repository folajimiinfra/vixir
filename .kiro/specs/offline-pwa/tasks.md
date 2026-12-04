# Implementation Tasks

- [x] 1. Add PWA web manifest (`apps/web/public/manifest.webmanifest`), icon metadata in `apps/web/index.html`, and app-shell service worker (`apps/web/public/sw.js`) registered in `apps/web/src/main.tsx` (_Req 1.1_)
- [x] 2. Add client-side `localStorage` fallback persistence and live sync status indicator (`Saved to DB` / `Saved locally` / `Saving...`) in `apps/web/src/store/labSessionStore.ts` and lab/student views (_Req 2.4_)
- [x] 3. Implement backend offline-late submission acceptance & teacher flagging (`SubmissionService` + `OfflineLateSubmissionTest`) (_Req 2.3_)
- [ ] 4. (P1) Add IndexedDB ordered event outbox and per-assignment offline download manager with bundle size display (_Req 1.2, 2.1–2.2_)
