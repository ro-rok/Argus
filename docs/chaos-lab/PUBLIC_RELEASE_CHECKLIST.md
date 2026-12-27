# Public release checklist

The repository is private. Visibility has not been changed.

## Done

- [x] History scanned on all refs; no real credential found
- [x] `.env*` ignored, `.env.example` files hold empty placeholders
- [x] Live API closed by default, with denial tests
- [x] Runtime npm dependencies audit clean
- [x] MIT licence present
- [x] README describes the current project
- [x] Simulated data labelled; earlier contaminated results labelled

## Yours to decide or do

- [ ] Accept that commit history exposes your personal email address, or ask for
      a history rewrite (needs a force push)
- [ ] Review `backend/chaos/artifacts/` and `docs/progress-notes.md`: working
      notes and raw run records that will be readable by anyone
- [ ] Merge `dev/chaos-lab-debugger` into `main` (this triggers Vercel)
- [ ] Find out why Vercel blocked deployments on 2026-12-23
- [ ] Turn on GitHub secret scanning and push protection
- [ ] Confirm CI is green on the commit you publish
- [ ] Set provider spending limits in the OpenAI and Groq dashboards
- [ ] Change the repository visibility

## Optional cleanup

- [ ] `backend/chaos/artifacts/` contains 63 records written by tests
      (`provider_source: "fake"`). Removing them was left to you.
- [ ] Development-tool audit findings and the `orjson` advisories
