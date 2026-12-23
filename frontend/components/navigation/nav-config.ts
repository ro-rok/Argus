/**
 * Canonical information architecture (top navigation + command palette both
 * read from this single list, so they can never drift apart).
 */
export const PRIMARY_NAV_ITEMS = [
  { label: "Dashboard", href: "/dashboard" },
  { label: "Investigate", href: "/investigate" },
  { label: "Incidents", href: "/incidents" },
  { label: "Experiments", href: "/experiments" },
  { label: "Chaos Lab", href: "/chaos" },
  { label: "Lab", href: "/lab" },
  { label: "Architecture", href: "/architecture" },
  { label: "Engineering", href: "/engineering" },
] as const;

export type PrimaryNavItem = (typeof PRIMARY_NAV_ITEMS)[number];

/** Workspace routes grouped under the Dashboard. They appear in the
 * workspace sub-navigation, the command palette, and the mobile menu, but
 * not in the top bar, which stays at the primary destinations. */
export const WORKSPACE_NAV_ITEMS = [
  { label: "Dashboard", href: "/dashboard" },
  { label: "Approvals", href: "/approvals" },
  { label: "Services", href: "/services" },
  { label: "Compare", href: "/compare" },
] as const;

/** The guided narrative, reached from the homepage, footer, mobile menu and
 * command palette. */
export const GUIDE_NAV_ITEMS = [{ label: "Walkthrough", href: "/walkthrough" }] as const;
