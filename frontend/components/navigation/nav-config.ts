/**
 * Canonical information architecture (top navigation + command palette both
 * read from this single list, so they can never drift apart).
 */
export const PRIMARY_NAV_ITEMS = [
  { label: "Investigate", href: "/investigate" },
  { label: "Incidents", href: "/incidents" },
  { label: "Lab", href: "/lab" },
  { label: "Architecture", href: "/architecture" },
  { label: "Engineering", href: "/engineering" },
] as const;

export type PrimaryNavItem = (typeof PRIMARY_NAV_ITEMS)[number];
