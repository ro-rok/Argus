# Design previews

## Run them

```bash
cd frontend && pnpm dev
```

Then open <http://localhost:3000/design-preview>. No backend or key is needed.
`?experiment=` and `?run=` select the data and survive switching designs.

| | Route | Best at | Weak at |
|---|---|---|---|
| A Mission Control | `/design-preview/mission-control` | Seeing the whole incident at once: map, health, telemetry, finding | Dense; a first-time visitor has no starting point |
| B Incident Forensics | `/design-preview/forensics` | Checking a claim down to the request and response | Needs interest and a wide screen |
| C Chaos Sandbox | `/design-preview/sandbox` | Playing: break a service and watch it spread | Generated runs have no AI diagnosis |
| D Evaluation Workbench | `/design-preview/workbench` | Showing rigour: frozen cases, denominators, failures | A table; says little to someone new |
| E Engineering Showcase | `/design-preview/showcase` | Explaining the idea in about a minute | Linear; slow for repeat use |

Also `/design-preview/failures`: where investigations went wrong.

## Recommendation

**E as the way in, with B behind its "Open the full debugger" link.** For a
portfolio visitor the question is whether they understand what the project does
before they leave, and E is the only one that answers it without prior knowledge.
B is the depth an interviewer will probe. D is worth linking from E's last
chapter, as it now is.

If you want one screen as the everyday experiment view instead, choose A.

This is a judgement from building and testing them. No user has tried them.

## Screenshots

`screenshots/`, desktop (1440 px) and phone (390 px) for each.
