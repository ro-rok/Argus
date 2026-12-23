import type { Mark, MarkKind, PairKind } from "@/lib/recorded/recorded-run";
import { cn } from "@/lib/utils";

/** Status marks. The shape carries the meaning and the colour repeats it. */
const GLYPHS: Record<MarkKind, React.ReactNode> = {
  supported: <path d="M2.5 6.5 5 9l4.8-6" />,
  recovered: <path d="M2.5 6.5 5 9l4.8-6" />,
  failed: <path d="m3 3 6 6M9 3 3 9" />,
  gap: <circle cx="6" cy="6" r="3.7" />,
  policy: <path d="M6 10V2.5M2.8 5.5 6 2.300l3.200 3.200" />,
  human: (
    <>
      <circle cx="6" cy="3.6" r="1.9" />
      <path d="M2.2 10.3c.3-2.5 1.8-3.7 3.8-3.7s3.500 1.200 3.800 3.700" />
    </>
  ),
  observation: <circle cx="6" cy="6" r="3.2" fill="currentColor" />,
  context: <path d="M2.5 2.5h7v7h-7zM4.5 5h3M4.5 7h3" />,
  unavailable: <path d="M2 6h1.5M5.2 6h1.6M8.5 6H10" />,
  neutral: <path d="M6 2.2 9.8 6 6 9.8 2.2 6z" />,
  evaluator: <path d="M2.5 9.5h7M4 9.5V6M6 9.5V3M8 9.5V4.5" />,
  inference: <path d="M9.8 6A3.8 3.8 0 1 1 6 2.2M6 3.8V6l1.7 1" />,
};

export function Glyph({ kind }: { kind: MarkKind }) {
  return (
    <svg className="g" viewBox="0 0 12 12" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
      {GLYPHS[kind]}
    </svg>
  );
}

export function StatusMark({ mark, className }: { mark: Mark; className?: string }) {
  return (
    <span className={cn("st", `k-${mark.kind}`, className)}>
      <Glyph kind={mark.kind} />
      <span>{mark.label}</span>
    </span>
  );
}

const BACK: Record<PairKind, React.ReactNode> = {
  held: <rect className="pb" x="18.5" y="3.5" width="17" height="13" />,
  apart: <rect className="pb" x="27" y="9" width="17" height="13" />,
  open: <rect className="pb" strokeDasharray="4 3" x="22.5" y="3.5" width="17" height="13" />,
  void: <rect className="pb" strokeDasharray="1.5 3" x="27" y="3.5" width="17" height="13" />,
  blank: null,
};

/** The citation figure: the front square is the answer, the back square is
 * the record it cites. How they sit is the check result, drawn. */
export function PairFigure({ kind }: { kind: PairKind }) {
  return (
    <svg className={cn("pair", `p-${kind}`)} viewBox="0 0 46 24" aria-hidden="true">
      {BACK[kind]}
      <rect className={kind === "blank" ? "pf empty" : "pf"} x="1.5" y="3.5" width="17" height="13" />
    </svg>
  );
}
