/**
 * Mirrors view state (a tab, a filter, a selection) into the current page's
 * query string. `router.replace` is not reliable for this: on a prerendered
 * page first opened with a query already in its address, a production build
 * ignores later query-only replaces. The native History API is what Next
 * documents for shallow changes, and `useSearchParams` follows it.
 */
export function replaceQuery(pathname: string, query: string): void {
  window.history.replaceState(null, "", query ? `${pathname}?${query}` : pathname);
}
