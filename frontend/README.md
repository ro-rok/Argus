# ARGUS Frontend

The product shell, visual design system, and application foundation for ARGUS
-- see `docs/progress-notes.md`'s M10.1 entry in the repo root for the full
design rationale. This package does not yet consume real incident data; it
establishes the system every future feature page inherits.

## Package manager

**pnpm.** No frontend existed in this repository before M10.1; pnpm was
chosen deliberately (fast, disk-efficient content-addressable store, first-class
Next.js/Vercel support) since no prior convention was established. Only
`pnpm-lock.yaml` is committed -- do not run `npm install` or `yarn install`
here, and do not add a second lockfile.

## Local development

```bash
cd frontend
pnpm install
cp .env.example .env.local   # optional -- defaults to http://localhost:8000
pnpm dev
```

Open http://localhost:3000. The app renders and is fully navigable with **no
backend running at all** -- the backend health badge will simply read
"Unavailable" until `backend/` is running locally (`uvicorn app.main:app`)
or `NEXT_PUBLIC_ARGUS_API_BASE_URL` points at a reachable instance.

## Scripts

```bash
pnpm dev             # start the dev server (Turbopack)
pnpm build           # production build
pnpm start           # serve the production build
pnpm lint            # eslint (flat config)
pnpm typecheck       # tsc --noEmit
pnpm test            # vitest run
pnpm test:watch      # vitest, watch mode
```

## Architecture at a glance

- **Next.js 16 (App Router, Turbopack), React 19, TypeScript (strict).**
- **Tailwind CSS v4**, CSS-first tokens (`app/globals.css`) -- see that
  file's own docstring for the full design-token architecture (background/
  surface/border/text/semantic/focus/shadow families).
- **shadcn/ui** (`components/ui/`) on top of **Base UI** primitives (not
  Radix -- this generation of the shadcn CLI moved to Base UI; components
  compose via a `render` prop, not `asChild`).
- **Zustand** for the one piece of small, persisted client UI state (Story/
  Engineering mode, `stores/presentation-mode.ts`) -- not used for
  server/remote data.
- **TanStack Query** for the backend health probe (`lib/hooks/use-backend-health.ts`)
  -- the only network data-fetching hook in this milestone.
- **motion** (the renamed `framer-motion`) for the four state-change motion
  primitives (`lib/motion/`, `components/motion/`) -- nothing animates on
  idle, see Visual Law 3 in `app/globals.css`'s docstring and
  `docs/progress-notes.md`.
- **cmdk** (via shadcn's `Command`) for the `Cmd/Ctrl+K` command palette.
- **lucide-react** for icons.
- **sonner** for toasts (mounted, not yet used by any real flow).

No React Flow, Recharts, or 3D libraries are installed yet -- they have no
consumer in this milestone (see Phase T dependency discipline in
`docs/progress-notes.md`'s M10.1 entry).

## Environment variables

See `.env.example`. `NEXT_PUBLIC_ARGUS_API_BASE_URL` is the only frontend
setting; no secrets belong here.

## Internal-only routes

`/foundation` is a design-system component gallery. It is **not** linked
in navigation and returns a real `404` (via `notFound()`) whenever
`NODE_ENV === "production"` -- i.e. in every production build and every
Vercel deployment, not merely "unlinked." It only renders in `pnpm dev`
(and in the test suite, which explicitly asserts this gating). See
`app/foundation/page.tsx`.
