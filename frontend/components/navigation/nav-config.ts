import { SHOWCASE, SHOWCASE_PATHS } from "@/lib/showcase";

/**
 * Canonical information architecture (top navigation + command palette both
 * read from this single list, so they can never drift apart).
 */
const ALL_PRIMARY_NAV_ITEMS = [
  { label: "Dashboard", href: "/dashboard" },
  { label: "Investigate", href: "/investigate" },
  { label: "Incidents", href: "/incidents" },
  { label: "Experiments", href: "/experiments" },
  { label: "Chaos", href: "/chaos" },
  { label: "Lab", href: "/lab" },
  { label: "Architecture", href: "/architecture" },
  { label: "Engineering", href: "/engineering" },
] as const;

export const PRIMARY_NAV_ITEMS = ALL_PRIMARY_NAV_ITEMS.filter((item) => !SHOWCASE || SHOWCASE_PATHS.includes(item.href));

export type PrimaryNavItem = (typeof ALL_PRIMARY_NAV_ITEMS)[number];

/** Workspace routes grouped under the Dashboard. They appear in the
 * workspace sub-navigation, the command palette, and the mobile menu, but
 * not in the top bar, which stays at the primary destinations. */
const ALL_WORKSPACE_NAV_ITEMS = [
  { label: "Dashboard", href: "/dashboard" },
  { label: "Approvals", href: "/approvals" },
  { label: "Services", href: "/services" },
  { label: "Compare", href: "/compare" },
] as const;

export const WORKSPACE_NAV_ITEMS = SHOWCASE ? [] : ALL_WORKSPACE_NAV_ITEMS;

/** The guided narrative, reached from the homepage, footer, mobile menu and
 * command palette. */
export const GUIDE_NAV_ITEMS = SHOWCASE ? [] : ([{ label: "Walkthrough", href: "/walkthrough" }] as const);
