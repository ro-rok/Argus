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
- [ ] Run one live gated investigation with real MongoDB and Redis before
      enabling the live API
- [ ] Confirm actual billed spend in the OpenAI and Groq dashboards
- [ ] Revisit the open dependency advisories
