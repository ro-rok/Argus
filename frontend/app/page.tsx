import { CitationKey, PersonDecides, RecordedLines } from "@/components/home/home-sections";
import { RecordedStage } from "@/components/home/recorded-stage";
import { loadRecordedHome } from "@/lib/recorded/load-recorded";
import { PageMotion } from "@/components/motion/page-motion";
import "./home.css";

/** The run the homepage opens on: the right service, for the wrong reason. */
const FEATURED_INCIDENT = "REAL-INC-005";

/**
 * The homepage shows one recorded run and what it got wrong, then what the
 * gaps mean, then all five runs at the same scale. Every fact is read from the
 * bundled showcase package while the page is prerendered, so it needs no
 * request and works with no backend. The eight-chapter narrative that used to
 * live here is at /walkthrough.
 */
export default function HomePage() {
  const { runs, heldValue } = loadRecordedHome();
  const featured = runs.find((run) => run.id === FEATURED_INCIDENT);
  if (!featured) throw new Error(`${FEATURED_INCIDENT} is missing from the showcase package.`);
  return (
    <div className="home">
      <RecordedStage run={featured} />
      <PageMotion id="below-hero" className="below" tabIndex={-1} marks>
        <CitationKey runs={runs} heldValue={heldValue} />
        <RecordedLines runs={runs} />
        <PersonDecides runs={runs} />
      </PageMotion>
    </div>
  );
}
