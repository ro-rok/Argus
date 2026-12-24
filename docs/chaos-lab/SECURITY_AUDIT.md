# Security audit

Date: 2026-12-24. Branch `dev/chaos-lab-debugger`.

**No scan proves a repository holds no secrets.** This records what was checked.

## Secret scanning

| Scope | Tool | Result |
|---|---|---|
| History, all refs | Gitleaks 8.30.1 | 4 findings, all false positives |
| Tracked and untracked (non-ignored) files | Gitleaks 8.30.1 | 3 findings, all false positives |
| History patterns (database URIs, provider keys, tokens, private keys) | manual regex | 7 matches, all placeholder hosts |
| `.env` files in any commit | `git log` | none |
| Local paths, personal email, real hostnames in tracked files | manual regex | only the Codespace path `/workspaces/Argus` and placeholders |
| Real captures | Gitleaks | no findings |
| Patches and the unpacked delivery archive (2026-12-24) | Gitleaks, pattern search | 2 findings, both empty `GROQ_API_KEY=` lines in an env example inside a patch |

The Gitleaks findings are empty `GROQ_API_KEY=` lines in the example env files
and a deliberately fake credential in
`backend/tests/test_real_incident_evidence_trace.py` that tests redaction.

No real credential was found committed, so no rotation is required on that basis.

The local `.env` holds real keys. It is ignored by git, was not read into any
report and is excluded from the delivery archive.

## API access

Before this work every API route was anonymous: anyone who could reach the
backend could start paid investigations, list all incidents and approve
remediations. Now (`backend/app/api/access.py`):

- closed unless `ARGUS_LIVE_API_ENABLED=true`
- bearer token compared in constant time; without one, only loopback callers
  outside production
- at most 2 investigations in flight and 10 an hour (configurable, per process)
- bounded input sizes; incident ids restricted to `[A-Za-z0-9._-]`
- the Next.js proxy forwards only the caller's own header and holds no token

Tests: `backend/tests/test_api_access.py`. `/health` is the only public route.

Limitations: one shared operator token, no user accounts, no per-user ownership
of incidents, limits reset on restart and are not shared between processes.

## Other controls

- Bundle loader rejects traversal, symlinks, oversized files, unknown fields and
  digest mismatches. The browser loads only same-origin files with validated ids.
- Ground truth is never opened on the agent path.
- Response headers: `nosniff`, `frame-ancestors 'none'`, `X-Frame-Options: DENY`,
  referrer and permissions policies. There is **no full script CSP**.
- CI: pinned actions, read-only token, no secrets in the capture workflow.
- Own-key judging is off by default; see `MODEL_CONFIGURATION.md`.
- Remediation stays simulated and behind human approval.
- No endpoint reaches Docker, a shell or the host.

## Dependencies

- `pnpm audit --prod`: no known vulnerabilities, after moving Next.js 16.2.10 to
  16.5.3 (which fixed critical and high advisories) and moving `shadcn` to
  development dependencies.
- `pnpm audit` including development tools: 46 (2 critical, 18 high), in build
  and test tooling that is not served. **Open.**
- `pip-audit` of the local environment: `orjson 3.13.0` has 4 advisories
  (PYSEC-2026-4403 to 4406) with no fixed version listed. **Open.** Python
  dependencies were not audited from a lockfile.

## Licences

The repository is MIT. Runtime npm dependencies are permissive, except
`@img/sharp-libvips` (LGPL-3.0-or-later, used unmodified through `sharp`).
Python dependency licences were not reviewed.

## Before making the repository public

- Every commit carries the author's personal email address. Publishing exposes
  it. Changing that means rewriting history, which has not been done.
- A `git stash` entry exists locally. Stashes are not pushed.
- `design-mockup/` and `recon/` are untracked and not published.
