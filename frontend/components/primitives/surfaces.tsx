import type { HTMLAttributes, ReactNode } from "react";
import { cn } from "@/lib/utils";

type SurfaceProps = HTMLAttributes<HTMLElement> & { children: ReactNode };

/** Working regions use value, rule, and spacing hierarchy instead of a
 * generic card treatment. They intentionally have no shadow. */
export function FieldSurface({ className, children, ...props }: SurfaceProps) {
  return <section className={cn("rounded-lg border border-rule-standard bg-surface-field", className)} {...props}>{children}</section>;
}

export function RailSurface({ className, children, ...props }: SurfaceProps) {
  return <aside className={cn("border-y border-rule-standard bg-surface-rail", className)} {...props}>{children}</aside>;
}

export function InspectorSurface({ className, children, ...props }: SurfaceProps) {
  return <aside className={cn("rounded-lg border border-rule-standard bg-surface-inspector", className)} {...props}>{children}</aside>;
}

/** An explicit human/approval boundary. Semantic color appears only on its
 * rule, while text and structure carry the meaning for all users. */
export function SemanticBoundary({ className, children, ...props }: SurfaceProps) {
  return <section className={cn("border-l-2 border-semantic-human bg-surface-annotation pl-4", className)} {...props}>{children}</section>;
}

export function StructuralRule({ className, ...props }: Omit<HTMLAttributes<HTMLHRElement>, "children">) {
  return <hr aria-hidden="true" className={cn("border-0 border-t border-rule-standard", className)} {...props} />;
}
