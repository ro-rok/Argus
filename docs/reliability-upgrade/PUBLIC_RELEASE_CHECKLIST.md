# Public release checklist

Nothing here has been deployed, pushed or made public.

- [x] Design chosen: the Engineering Showcase is the homepage
- [ ] Decide on the personal email in commit history
- [ ] Review the diff and merge `dev/reliability-design-upgrade`
- [x] Recorded-only public mode unchanged; BYOK off
- [x] Preview routes redirected in showcase mode; `/` now serves the Showcase
      there too, where it used to redirect to the experiments
- [x] Published runs carry no prompt text
- [x] No secret found by the scans in `SECURITY_AUDIT.md`
- [x] Live gated investigation stored in real MongoDB (`LIVE_CHECK.md`)
- [ ] Fix `REDIS_URL` and run one through alert ingest and the worker before
      enabling the live API
- [ ] Confirm actual billed spend in the OpenAI and Groq dashboards
- [ ] Revisit the open dependency advisories
