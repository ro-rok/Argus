import type { NextConfig } from "next";
import { HIDDEN_IN_SHOWCASE, SHOWCASE } from "./lib/showcase";

const nextConfig: NextConfig = {
  /* The dev-only on-screen indicator overlaps bottom-left UI during visual
   * QA screenshots; it has no effect on production output. */
  devIndicators: false,
  // Do not add upgrade instructions for coding agents to AGENTS.md.
  experimental: { agentUpgrade: false },
  async redirects() {
    if (!SHOWCASE) return [];
    return HIDDEN_IN_SHOWCASE.map((source) => ({ source, destination: "/experiments", permanent: false }));
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Content-Security-Policy", value: "frame-ancestors 'none'; object-src 'none'; base-uri 'self'" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        ],
      },
    ];
  },
};

export default nextConfig;
