import { Showcase } from "@/components/design-preview/showcase";

/**
 * The homepage is the guided showcase: one recorded incident in six chapters,
 * read from the bundled experiment files, so it needs no backend. The earlier
 * homepage is at /recorded-run.
 */
export default function HomePage() {
  return <Showcase home />;
}
