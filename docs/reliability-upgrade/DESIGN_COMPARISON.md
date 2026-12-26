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

## Chosen: E is the homepage

Decided 2026-12-27. `/` serves the Showcase, in showcase mode too, without the
preview banner or design switcher. The earlier homepage is at `/recorded-run`.

For a portfolio visitor the question is whether they understand what the project
does before they leave, and E answers it without prior knowledge. Its "Open the
full debugger" link goes to the existing `/experiments/<id>` page, not to B; B
remains a preview.

This is a judgement from building and testing them. No user has tried them.

## Screenshots

`screenshots/`, desktop (1440 px) and phone (390 px) for each.
