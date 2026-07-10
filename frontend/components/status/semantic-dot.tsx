import { SEMANTIC_ROLE_CLASSES, type SemanticRole } from "@/lib/design/semantics";
import { StatusPulseDot } from "@/components/motion/primitives";
import { cn } from "@/lib/utils";

type SemanticDotProps = {
  role: SemanticRole;
  /** Only ever animates when true (Visual Law 3: pulse during actual
   * running state only). */
  active?: boolean;
  className?: string;
  "aria-label"?: string;
};

/** A standalone semantic-colored dot, for contexts denser than a full
 * StatusBadge (e.g. inline within a metadata row or evidence card header). */
export function SemanticDot({ role, active = false, className, "aria-label": ariaLabel }: SemanticDotProps) {
  return (
    <span
      role={ariaLabel ? "img" : undefined}
      aria-label={ariaLabel}
      className={cn("inline-flex", SEMANTIC_ROLE_CLASSES[role].text)}
    >
      <StatusPulseDot active={active} className={cn("size-2 rounded-full", SEMANTIC_ROLE_CLASSES[role].dot, className)} />
    </span>
  );
}
