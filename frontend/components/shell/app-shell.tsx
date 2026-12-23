import type { ReactNode } from "react";
import { TopNavigation } from "@/components/navigation/top-navigation";
import { MobileTabBar } from "@/components/navigation/mobile-tab-bar";
import { Footer } from "@/components/shell/footer";

/**
 * The one application shell every route renders inside. `id="main-content"`
 * is the SkipToContent target (Phase P).
 */
export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-svh flex-col max-lg:pb-[calc(3.75rem+env(safe-area-inset-bottom))] print:pb-0">
      <TopNavigation />
      <main id="main-content" className="flex-1">
        {children}
      </main>
      <Footer />
      <MobileTabBar />
    </div>
  );
}
