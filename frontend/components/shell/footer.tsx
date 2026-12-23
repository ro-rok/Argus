export function Footer() {
  return (
    <footer className="border-t border-rule-standard print:hidden">
      <div className="mx-auto flex max-w-[1440px] flex-col items-start justify-between gap-3 px-4 py-8 text-xs text-text-muted sm:flex-row sm:items-center sm:px-6 lg:px-8">
        <p className="font-mono">ARGUS · AI incident investigation, made inspectable.</p>
        <p>Every node inspectable. Every claim traceable. Every failure honest.</p>
      </div>
    </footer>
  );
}
