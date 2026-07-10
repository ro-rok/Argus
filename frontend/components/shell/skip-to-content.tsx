/**
 * Accessibility foundation (Phase P): a visually-hidden-until-focused link
 * that lets keyboard/screen-reader users jump straight past the top
 * navigation to the page's main content. Must be the first focusable
 * element in the document.
 */
export function SkipToContent() {
  return (
    <a
      href="#main-content"
      className="sr-only focus-visible:not-sr-only focus-visible:fixed focus-visible:top-3 focus-visible:left-3 focus-visible:z-[100] focus-visible:rounded-md focus-visible:border focus-visible:border-border-strong focus-visible:bg-surface focus-visible:px-4 focus-visible:py-2 focus-visible:text-sm focus-visible:font-medium focus-visible:text-text-primary focus-visible:shadow-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
    >
      Skip to content
    </a>
  );
}
