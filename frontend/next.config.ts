import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* The dev-only on-screen indicator overlaps bottom-left UI during visual
   * QA screenshots; it has no effect on production output. */
  devIndicators: false,
};

export default nextConfig;
