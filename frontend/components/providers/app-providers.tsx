"use client";

import { useEffect, useState, type ReactNode } from "react";
import dynamic from "next/dynamic";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { TooltipProvider } from "@/components/ui/tooltip";
import { bootstrapPresentationModeHydration } from "@/stores/presentation-mode";
import { usePresentationMode } from "@/lib/hooks/use-presentation-mode";
import { useTheme } from "@/lib/hooks/use-theme";

// Sonner has no invisible-until-toasted content -- deferring its chunk off
// the initial bundle costs nothing visually and keeps it out of every
// route's critical path.
const Toaster = dynamic(() => import("@/components/ui/sonner").then((mod) => mod.Toaster), { ssr: false });

function PresentationModeHydrationGate() {
  // Client-only, mount-time rehydration -- see stores/presentation-mode.ts's
  // module docstring for why this (and not persist's own
  // auto-hydration-on-store-creation default, and not a module-top-level
  // call) is the safe place to trigger it.
  useEffect(() => {
    bootstrapPresentationModeHydration();
  }, []);
  return null;
}

/** Presentation density is an inherited visual concern only. It does not
 * select data, alter a route, or participate in any projection. */
function PresentationModeScope({ children }: { children: ReactNode }) {
  const { mode } = usePresentationMode();
  return <div className="argus-presentation-scope contents" data-presentation-mode={mode}>{children}</div>;
}

export function AppProviders({ children }: { children: ReactNode }) {
  const { theme } = useTheme();
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            // Foundation-phase default: no aggressive background refetching
            // for a product with no live data sources yet. Individual
            // queries (e.g. the backend health probe) override this.
            staleTime: 30_000,
            retry: 1,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      <TooltipProvider delay={200}>
        <PresentationModeHydrationGate />
        <PresentationModeScope>{children}</PresentationModeScope>
        <Toaster theme={theme} position="bottom-right" />
      </TooltipProvider>
    </QueryClientProvider>
  );
}
