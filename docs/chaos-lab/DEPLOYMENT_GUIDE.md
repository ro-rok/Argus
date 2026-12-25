# Deployment and cost

Nothing has been deployed by this work. The redesigned frontend and everything
described here is on the branch `dev/chaos-lab-debugger`.

## Recommended: frontend only

The public experience (experiments, playback, debugger, comparison, Chaos Lab) is
static files plus code in the browser. It needs only the Next.js app on Vercel.

- Root directory `frontend`.
- No environment variables are required. Without
  `NEXT_PUBLIC_ARGUS_API_BASE_URL`, the header honestly shows the backend as not
  connected.
- It makes no model call and keeps working when any backend is asleep.

`frontend/public/experiments` is committed. After changing `experiments/`, run
`pnpm sync:experiments`; a unit test fails if you forget.

## Optional: live investigation

Render (API and worker in one web service), MongoDB Atlas, Redis and Groq, as in
`docs/M11_DEPLOYMENT.md`. In addition:

| Variable | Value |
|---|---|
| `ARGUS_ENV` | `production` |
| `ARGUS_LIVE_API_ENABLED` | `true` |
| `ARGUS_OPERATOR_TOKEN` | a long random string |

Every `/alerts` and `/incidents` route then needs
`Authorization: Bearer <token>`. `/health` stays public.

The deployed web UI has **no way to enter the token**, so on a deployment live
investigation is an operator action against the API, for example with `curl`.
Public visitors cannot start one. Adding sign-in is future work.

Locally, set `ARGUS_LIVE_API_ENABLED=true` with no token and the UI works through
the Next.js proxy, because the request reaches the API from this machine.

## Cost

| Item | Expected | Verified? |
|---|---|---|
| Vercel (hobby) | free for a personal portfolio | terms not re-checked |
| Render free web service | sleeps when idle; cold start of tens of seconds; limited memory | **not verified**; measure before relying on it |
| MongoDB Atlas M0, free Redis | free within storage and connection limits | **not verified** |
| Groq | free tier with low limits; paid per token | limits conflict across Groq's pages |
| GitHub Actions captures | about 8 minutes per scenario | private repositories have a monthly minute allowance |
| OpenAI | only local judging | see the evaluation report |

A simulated diagnosis cost a few US cents at list price. See
`MODEL_CONFIGURATION.md`.

## Known blockers

- Vercel deployments for this repository showed "Deployment was blocked" on
  2026-12-23. The cause was not established. Check the Vercel dashboard.
- Free-tier memory has not been tested with the worker and API in one process
  group on current dependencies.

## Putting it on a portfolio site

Set `NEXT_PUBLIC_ARGUS_SHOWCASE=true` on the frontend host and redeploy. The
value is read at build time.

- The site offers Experiments, the Chaos Lab and Architecture. Every other page
  redirects to the experiments. Nothing is deleted; unset the variable to get
  them back.
- No backend, database or key is needed.
- It publishes only the runs in `frontend/featured-runs.json`. They are unaltered
  and labelled as selected, so they are not a measure of accuracy. The full
  record stays in `experiments/` and `EVALUATION_REPORT.md`.
- No prompt text is published. This hides prompts from the site, not from anyone
  reading the source once the repository is public.

To change the selection, edit that file and run `pnpm sync:experiments`. A test
refuses a featured run that named the wrong component.

Check the build with `pnpm test:e2e:showcase`.
