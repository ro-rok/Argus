import Link from "next/link";
import { ArgusMark } from "@/components/shell/argus-mark";
import { SHOWCASE } from "@/lib/showcase";

export function Footer() {
  return (
    <footer className="border-t border-rule-standard print:hidden">
      <div className="mx-auto flex max-w-[1760px] flex-col items-start justify-between gap-3 px-4 py-8 text-sm text-text-muted sm:flex-row sm:items-center sm:px-6 lg:px-8">
        <p className="flex items-center gap-2.5">
          <ArgusMark className="size-5" />
          {SHOWCASE ? "ARGUS. Every claim traceable." : "ARGUS. Every claim traceable, every failure honest."}
        </p>
        {SHOWCASE ? null : (
          <p className="flex gap-6">
            <Link href="/recorded-run" className="inline-flex min-h-6 items-center underline decoration-border-strong underline-offset-4 hover:text-text-primary">
              Recorded run
            </Link>
            <Link href="/walkthrough" className="inline-flex min-h-6 items-center underline decoration-border-strong underline-offset-4 hover:text-text-primary">
              Walkthrough
            </Link>
          </p>
        )}
      </div>
    </footer>
  );
}
