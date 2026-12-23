import { cn } from "@/lib/utils";

/** The ARGUS iris. Decorative wherever the wordmark sits beside it. */
export function ArgusMark({ className }: { className?: string }) {
  return (
    <svg className={cn("size-6 shrink-0", className)} viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
      <circle cx="16" cy="16" r="14" />
      <path d="M16 2 22.5 13.5M30 16H17M23 28.1 16.5 16.9M9.5 27.4 16 16M2 16h13M9 3.9 15.6 15.2" />
      <circle cx="16" cy="16" r="5.2" />
    </svg>
  );
}
