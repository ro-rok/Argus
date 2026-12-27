# Security recheck

Date: 2026-12-26, rechecked 2026-12-27. Extends `../chaos-lab/SECURITY_AUDIT.md`. **No scan proves a
repository holds no secrets.**

## Secret scanning

| Scope | Tool | Result |
|---|---|---|
| History, all refs (149 commits at scan time) | Gitleaks 8.30.1 | 5 findings, all false positives |
| Tracked and non-ignored files | Gitleaks 8.30.1 | 4 findings, all false positives |
| `.env` files in any commit | `git log` | none |
| Delivery archive | Gitleaks | recorded in the archive's `MANIFEST.json` |

False positives: empty `GROQ_API_KEY=` lines in the example env files and in the
documented test command in `PROGRESS.md` (a file since removed), and one deliberately fake credential in
`backend/tests/test_real_incident_evidence_trace.py` that tests redaction.

## This change

- No new API route and no new server-side model call reachable by a visitor.
- The previews read same-origin static files; browser tests fail on any external
  or `/api/argus` request.
- OpenAI models can only be pinned from the command line. The bring-your-own-key
  path is unchanged and off by default.
- Ground truth is requested by the browser only after "Reveal ground truth" in the
  previews that hide it. The workbench and failures pages show expected answers by
  design; they are evaluation records.
- Published files carry no prompt text (tested).
- Remediation is now refused unless the cause is confirmed, and still needs human
  approval.

## Dependencies

No dependency was added or changed. Audits rerun 2026-12-27 with the same results.

- `pnpm audit --prod`: no known vulnerabilities.
- `pnpm audit` with development tools: 46 (4 low, 22 moderate, 18 high,
  2 critical), unchanged, in tooling that is not served. **Open.**
- `pip-audit`: `orjson 3.13.0`, PYSEC-2026-4403 to 4406, no fixed version listed.
  **Open.**

## Before making the repository public

- **Every commit carries the author's personal email address.** Publishing exposes
  it; changing that rewrites history, which has not been done.
- A local `git stash` entry exists. Stashes are not pushed.
- `design-mockup/` and `recon/` are untracked and not published.
- `backend/evaluations/heldout/` contains judge requests, which are prompt text.
