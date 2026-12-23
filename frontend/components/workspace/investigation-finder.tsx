"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { History, SearchX, X } from "lucide-react";
import { EmptyState } from "@/components/primitives/states";
import { UnavailableState } from "@/components/status/unavailable-state";
import { Button } from "@/components/ui/button";
import { useInvestigationIndex } from "@/lib/hooks/use-investigation-index";
import { useRecentSearches } from "@/lib/hooks/use-recent-searches";
import {
  DEFAULT_FILTERS,
  STATUS_GROUP_LABELS,
  collectServices,
  filterInvestigations,
  filtersToSearchParams,
  hasActiveFilters,
  parseFilters,
  type InvestigationFilters,
  type StatusGroup,
} from "@/lib/workspace/investigation-index";
import { InvestigationResults, InvestigationResultsSkeleton } from "./investigation-results";
import { Panel, SearchField, SegmentedControl } from "./workspace-ui";

const STATUS_OPTIONS: ("all" | StatusGroup)[] = ["all", "active", "awaiting_approval", "completed", "escalated", "failed"];

/**
 * Search and filter across live investigations and the accepted replay
 * corpus. Filters live in the URL (`?q=&source=&status=&service=`) so a
 * view can be bookmarked or shared; recent queries are kept per browser.
 */
export function InvestigationFinder() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const index = useInvestigationIndex();
  const { recent, remember, clear } = useRecentSearches();

  // Local state is the single source of truth; the URL mirrors it. Building
  // each commit from the URL instead would race: a filter click and the
  // debounced query write could each start from a URL the other had not
  // updated yet.
  const [filters, setFilters] = useState<InvestigationFilters>(() => parseFilters(searchParams));
  const query = filters.q;
  const setQuery = (q: string) => setFilters((current) => ({ ...current, q }));
  const inputRef = useRef<HTMLInputElement>(null);
  const lastQuery = useRef(filters.q);

  function commit(next: InvestigationFilters) {
    setFilters(next);
  }

  // State -> URL. Free-text edits are debounced; discrete filters apply at
  // once (and flush any pending query edit with them).
  useEffect(() => {
    const delay = filters.q !== lastQuery.current ? 250 : 0;
    lastQuery.current = filters.q;
    const handle = window.setTimeout(() => {
      const params = filtersToSearchParams(filters).toString();
      if (params === window.location.search.replace(/^\?/, "")) return;
      router.replace(params ? `${pathname}?${params}` : pathname, { scroll: false });
    }, delay);
    return () => window.clearTimeout(handle);
  }, [filters, pathname, router]);

  // "/" focuses search from anywhere on the page that is not a text field.
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey) return;
      const target = event.target as HTMLElement | null;
      if (target && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName))) return;
      event.preventDefault();
      inputRef.current?.focus();
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, []);

  const services = useMemo(() => collectServices(index.entries), [index.entries]);
  const results = useMemo(() => filterInvestigations(index.entries, filters), [index.entries, filters]);
  const sourceCounts = useMemo(() => {
    const withoutSource = filterInvestigations(index.entries, { ...filters, source: "all" });
    return {
      all: withoutSource.length,
      live: withoutSource.filter((entry) => entry.source === "live").length,
      replay: withoutSource.filter((entry) => entry.source === "replay").length,
    };
  }, [index.entries, filters]);

  const active = hasActiveFilters(filters);
  const resetAll = () => commit(DEFAULT_FILTERS);

  const liveNotice =
    index.live.state === "unconfigured" || index.live.state === "error" ? index.live.reason : null;

  return (
    <Panel
      title="Find an investigation"
      count={index.isLoading ? null : `${results.length} of ${index.entries.length}`}
      aria-label="Find an investigation"
      actions={
        active ? (
          <Button variant="ghost" size="sm" onClick={resetAll}>
            <X aria-hidden />
            Clear filters
          </Button>
        ) : null
      }
    >
      <div className="flex flex-col gap-3 border-b border-rule-quiet p-4">
        <SearchField
          inputRef={inputRef}
          label="Search investigations"
          value={query}
          onChange={setQuery}
          onSubmit={(value) => remember(value)}
          placeholder="Search by ID, service, alert text, fault class…"
          hint="/"
        />
        <div className="flex flex-wrap items-center gap-2">
          <SegmentedControl
            label="Source"
            value={filters.source}
            onChange={(source) => commit({ ...filters, source })}
            options={[
              { value: "all", label: "All", count: index.isLoading ? null : sourceCounts.all },
              { value: "live", label: "Live", count: index.live.state === "ready" ? sourceCounts.live : null },
              { value: "replay", label: "Accepted replays", count: index.corpus.isLoading ? null : sourceCounts.replay },
            ]}
          />
          <FilterSelect
            label="Status"
            value={filters.status}
            onChange={(status) => commit({ ...filters, status: status as InvestigationFilters["status"] })}
            options={STATUS_OPTIONS.map((value) => ({ value, label: value === "all" ? "Any status" : STATUS_GROUP_LABELS[value] }))}
          />
          <FilterSelect
            label="Service"
            value={filters.service}
            onChange={(service) => commit({ ...filters, service })}
            options={[{ value: "", label: "Any service" }, ...services.map((service) => ({ value: service, label: service }))]}
          />
        </div>
        {recent.length > 0 && !query ? (
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="mr-1 inline-flex items-center gap-1 font-mono text-[0.625rem] uppercase tracking-[0.12em] text-text-muted">
              <History aria-hidden className="size-3" />
              Recent
            </span>
            {recent.map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => setQuery(item)}
                className="max-w-56 truncate rounded-sm border border-rule-standard px-2 py-0.5 text-xs text-text-secondary transition-colors hover:border-rule-emphasized hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
              >
                {item}
              </button>
            ))}
            <button
              type="button"
              onClick={clear}
              className="ml-1 text-xs text-text-muted underline-offset-4 hover:text-text-secondary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
            >
              Clear history
            </button>
          </div>
        ) : null}
      </div>

      {liveNotice ? <UnavailableState reason={liveNotice} className="border-x-0 border-t-0" /> : null}

      <div aria-live="polite" className="sr-only">
        {index.isLoading ? "" : `${results.length} investigations match`}
      </div>

      {index.isLoading && index.entries.length === 0 ? (
        <InvestigationResultsSkeleton />
      ) : results.length > 0 ? (
        <InvestigationResults entries={results} query={query} aria-label="Matching investigations" />
      ) : index.entries.length === 0 ? (
        <EmptyState
          className="border-y-0"
          title="No investigations available"
          description="Neither live investigations nor accepted replays could be loaded. Start a new investigation, or try again once the backend is reachable."
        />
      ) : (
        <EmptyState
          className="border-y-0"
          icon={<SearchX className="size-6" />}
          title="No investigations match"
          description={
            filters.source === "live" && index.live.state !== "ready"
              ? "Live investigations are unavailable right now, so this filter cannot match anything."
              : "Try a broader search term, or clear the status and service filters."
          }
          action={
            <Button variant="outline" size="sm" onClick={resetAll}>
              Clear filters
            </Button>
          }
        />
      )}
    </Panel>
  );
}

function FilterSelect({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: { value: string; label: string }[];
  onChange: (value: string) => void;
}) {
  const isSet = value !== "" && value !== "all";
  return (
    <label className="relative inline-flex items-center">
      <span className="sr-only">{label}</span>
      <select
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className={
          "h-8 max-w-48 appearance-none rounded-md border bg-surface-annotation pl-2.5 pr-7 text-xs font-medium transition-colors hover:border-rule-emphasized focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring " +
          (isSet ? "border-rule-emphasized text-text-primary" : "border-rule-standard text-text-secondary")
        }
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <svg aria-hidden viewBox="0 0 10 6" className="pointer-events-none absolute right-2.5 h-1.5 w-2.5 text-text-muted">
        <path d="M1 1l4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.4" />
      </svg>
    </label>
  );
}
