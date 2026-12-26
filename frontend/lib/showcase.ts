/**
 * Showcase mode, for putting the site on a portfolio: it offers only the
 * guided homepage, the experiments, the Chaos Lab and the architecture page. The other pages are
 * still in the code and come back when the variable is unset. Read at build time.
 */
export const SHOWCASE = process.env.NEXT_PUBLIC_ARGUS_SHOWCASE === "true";

export const SHOWCASE_PATHS: readonly string[] = ["/experiments", "/chaos", "/architecture"];

/** Pages that are redirected to the experiments in showcase mode. */
export const HIDDEN_IN_SHOWCASE = [
  "/recorded-run",
  "/dashboard",
  "/investigate",
  "/incidents",
  "/incidents/:path*",
  "/approvals",
  "/services",
  "/services/:path*",
  "/compare",
  "/lab",
  "/lab/:path*",
  "/engineering",
  "/walkthrough",
  "/design-preview",
  "/design-preview/:path*",
];
