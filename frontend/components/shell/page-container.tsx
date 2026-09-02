import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

type PageContainerProps = {
  children: ReactNode;
  className?: string;
  /**
   * "wide" -- instrument/dense surfaces (Visual Law 2): full 1440px rail,
   * matching the navigation width.
   * "prose" -- editorial surfaces (Visual Law 1): a narrower, intentional
   * text measure with large margins, never stretching headline/body copy
   * across an ultrawide/4K viewport.
   */
  size?: "wide" | "prose";
};

export function PageContainer({ children, className, size = "wide" }: PageContainerProps) {
  return (
    <div
      className={cn(
        "mx-auto w-full min-w-0 px-4 sm:px-6 lg:px-8",
        size === "wide" ? "max-w-[1440px]" : "max-w-[48rem]",
        className,
      )}
    >
      {children}
    </div>
  );
}
