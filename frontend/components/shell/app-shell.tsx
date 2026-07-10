import type { ReactNode } from "react";
import { TopNavigation } from "@/components/navigation/top-navigation";
import { Footer } from "@/components/shell/footer";

/**
 * The one application shell every route renders inside. `id="main-content"`
 * is the SkipToContent target (Phase P).
 */
export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-svh flex-col">
      <TopNavigation />
      <main id="main-content" className="flex-1">
        {children}
      </main>
      <Footer />
    </div>
  );
}
