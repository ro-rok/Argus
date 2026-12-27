import type { Metadata } from "next";
import dynamic from "next/dynamic";
import Link from "next/link";
import { PageContainer } from "@/components/shell/page-container";
import { SectionBoundary } from "@/components/homepage/section-boundary";
import { HeroSection } from "@/components/homepage/hero-section";
import { NarrativeStage } from "@/components/homepage/narrative-stage";
import { Chapter } from "@/components/homepage/chapter";
import { FinalCtaSection } from "@/components/homepage/final-cta-section";
import { EvidenceSourcesSection } from "@/components/homepage/evidence-sources-section";
import { HOMEPAGE_CHAPTERS } from "@/lib/homepage/chapters";

// Below-the-fold chapter content: still server-rendered into the initial
// HTML (ssr defaults to true), but split into its own chunks so hydration JS
// for a chapter the reader has not reached is not part of the bundle the
// hero competes with.
const DisturbanceSection = dynamic(() =>
  import("@/components/homepage/disturbance-section").then((mod) => mod.DisturbanceSection),
);
const TheaterPreviewSection = dynamic(() =>
  import("@/components/homepage/theater-preview-section").then((mod) => mod.TheaterPreviewSection),
);
const CausalClaimSection = dynamic(() =>
  import("@/components/homepage/causal-claim-section").then((mod) => mod.CausalClaimSection),
);
const GroundingCaseStudySection = dynamic(() =>
  import("@/components/homepage/grounding-case-study-section").then((mod) => mod.GroundingCaseStudySection),
);
const AuthorityBoundarySection = dynamic(() =>
  import("@/components/homepage/authority-boundary-section").then((mod) => mod.AuthorityBoundarySection),
);
const RecoverySection = dynamic(() =>
  import("@/components/homepage/recovery-section").then((mod) => mod.RecoverySection),
);
const FaultClassSection = dynamic(() =>
  import("@/components/homepage/fault-class-section").then((mod) => mod.FaultClassSection),
);
const EngineeringEvolutionSection = dynamic(() =>
  import("@/components/homepage/engineering-evolution-section").then((mod) => mod.EngineeringEvolutionSection),
);
const ModelComparisonSection = dynamic(() =>
  import("@/components/homepage/model-comparison-section").then((mod) => mod.ModelComparisonSection),
);
const HeadlineMetricsSection = dynamic(() =>
  import("@/components/homepage/headline-metrics-section").then((mod) => mod.HeadlineMetricsSection),
);
const ArchitectureTeaserSection = dynamic(() =>
  import("@/components/homepage/architecture-teaser-section").then((mod) => mod.ArchitectureTeaserSection),
);

const [
  disturbance,
  observation,
  investigation,
  hypothesis,
  proof,
  authority,
  recovery,
  record,
] = HOMEPAGE_CHAPTERS;

/**
 * Phase 4: one investigation as a guided narrative. It was the homepage until
 * the Copper redesign gave that place to a single recorded run.
 *
 * Eight chapters carry the reader from an incomplete signal, through
 * evidence and an explicitly unproven claim, to a human decision and a
 * separately verified recovery. Ordering, anchors, questions and provenance
 * lines all come from `lib/homepage/chapters.ts`; every asserted fact comes
 * from `lib/homepage/*` builders reading already-accepted artifacts
 * (REAL-INC-001..005, the semantic-grounding evaluation, model-comparison
 * shadow runs). Nothing on this page is a live metric, a simulated dashboard
 * or an invented number.
 *
 * `NarrativeStage` is presentation only: it measures the chapters, maps
 * scroll onto a fractional chapter index, and renders the persistent
 * Investigation Field beside them. It owns no incident state -- the
 * Investigation Theater and the Evidence Graph remain the only authorities
 * over that.
 *
 * Each chapter keeps its own `SectionBoundary` so one chapter failing to
 * render never takes down the rest of the narrative (Phase R).
 */
export const metadata: Metadata = {
  title: "Walkthrough",
  description: "One recorded incident in eight chapters, from an incomplete signal to a citable record.",
};

export default function WalkthroughPage() {
  return (
    <PageContainer size="wide" className="argus-homepage" motion={false}>
      <SectionBoundary sectionLabel="Hero">
        <HeroSection />
      </SectionBoundary>

      <NarrativeStage>
        <SectionBoundary sectionLabel="Chapter 01, Disturbance">
          <Chapter
            chapter={disturbance}
            index={0}
            lead={
              <>
                A P1 alert is a description of a symptom, not a diagnosis. It names what someone noticed and
                leaves everything that matters open.
              </>
            }
          >
            <DisturbanceSection />
          </Chapter>
        </SectionBoundary>

        <SectionBoundary sectionLabel="Chapter 02, Observation">
          <Chapter
            chapter={observation}
            index={1}
            lead={
              <>
                ARGUS reads the systems under investigation directly: metrics, structured logs, deploy
                history, and hybrid retrieval over runbooks. One of those four sources is simulated, and the
                page says which.
              </>
            }
          >
            <EvidenceSourcesSection />
          </Chapter>
        </SectionBoundary>

        <SectionBoundary sectionLabel="Chapter 03, Investigation">
          <Chapter
            chapter={investigation}
            index={2}
            lead={
              <>
                Evidence only becomes an investigation once it has an order. Every stage below is a real
                projected REAL-INC-003 event; select one to see what the run actually observed there.
              </>
            }
          >
            <TheaterPreviewSection />
          </Chapter>
        </SectionBoundary>

        <SectionBoundary sectionLabel="Chapter 04, Hypothesis">
          <Chapter
            chapter={hypothesis}
            index={3}
            lead={
              <>
                ARGUS commits to a structured explanation across five dimensions, and each one names the
                evidence it rests on. Every dimension below passed the structural grounding contract.
              </>
            }
          >
            <CausalClaimSection />
          </Chapter>
        </SectionBoundary>

        <SectionBoundary sectionLabel="Chapter 05, Proof">
          <Chapter
            chapter={proof}
            index={4}
            lead={
              <>
                REAL-INC-005 produced a claim that cites a real log search and passes every structural
                check. Then a semantic pass asked whether that search supports the claim. Step through it.
              </>
            }
          >
            <GroundingCaseStudySection />
          </Chapter>
        </SectionBoundary>

        <SectionBoundary sectionLabel="Chapter 06, Authority">
          <Chapter
            chapter={authority}
            index={5}
            lead={
              <>
                An investigation can reach a confident conclusion and still have no authority to act on it.
                Remediation is gated, and the gate has more than one real outcome.
              </>
            }
          >
            <AuthorityBoundarySection />
          </Chapter>
        </SectionBoundary>

        <SectionBoundary sectionLabel="Chapter 07, Recovery">
          <Chapter
            chapter={recovery}
            index={6}
            lead={
              <>
                Proposing an action is not the same as the system getting better. In the accepted corpus those
                are separate records, written by different actors, several events apart.
              </>
            }
          >
            <RecoverySection />
          </Chapter>
        </SectionBoundary>

        <SectionBoundary sectionLabel="Chapter 08, Record">
          <Chapter
            chapter={record}
            index={7}
            lead={
              <>
                What is left is not a resolved ticket. It is a replayable transcript, a citable evidence
                appendix, a grounding verdict and a disclosed set of limitations -- for this incident and for
                the corpus around it.
              </>
            }
          >
            <div className="flex flex-col gap-16">
              <HeadlineMetricsSection />

              <RecordSubsection
                label="Fault-class breadth"
                description="Three real fault classes, each backed by a live chaos-engineering acceptance run against a real testbed."
              >
                <FaultClassSection />
              </RecordSubsection>

              <RecordSubsection
                label="An engineering arc, not a demo"
                description="REAL-INC-001 to 003, as the tool-query contract and the causal contract tightened."
              >
                <EngineeringEvolutionSection />
              </RecordSubsection>

              <RecordSubsection
                label="Same evidence, different models"
                description="Production diagnosis runs on Llama 3.3 70B. gpt-oss-120b and GPT-5.5 appear only in bounded shadow-comparison and semantic-judge roles."
              >
                <ModelComparisonSection />
              </RecordSubsection>

              <RecordSubsection
                label="How an investigation actually runs"
                description="The components behind the eight chapters above, marked real or simulated."
              >
                <ArchitectureTeaserSection />
              </RecordSubsection>
            </div>
          </Chapter>
        </SectionBoundary>
      </NarrativeStage>

      <SectionBoundary sectionLabel="Final call to action">
        <FinalCtaSection />
      </SectionBoundary>

      <nav aria-label="Chapter index" className="border-t border-rule-quiet py-10">
        <p className="text-annotation first-letter:uppercase text-text-muted">Chapters</p>
        <ol className="mt-4 grid gap-x-8 gap-y-2 sm:grid-cols-2 lg:grid-cols-4">
          {HOMEPAGE_CHAPTERS.map((entry) => (
            <li key={entry.id}>
              <Link
                href={`#${entry.id}`}
                className="group flex items-baseline gap-3 py-1 text-sm text-text-muted transition-colors duration-[var(--motion-control)] hover:text-text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
              >
                <span className="font-mono text-annotation tabular-nums text-text-secondary">
                  {entry.number}
                </span>
                <span>{entry.title}</span>
              </Link>
            </li>
          ))}
        </ol>
      </nav>
    </PageContainer>
  );
}

/** A titled block inside chapter 08. Uses `h3` so the chapter's own `h2`
 * stays the single heading for the chapter. */
function RecordSubsection({
  label,
  description,
  children,
}: {
  label: string;
  description: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-2 border-t border-rule-quiet pt-5">
        <h3 className="text-section-title font-medium tracking-[-0.015em] text-text-primary">{label}</h3>
        <p className="max-w-[62ch] text-sm leading-relaxed text-text-muted">{description}</p>
      </div>
      {children}
    </div>
  );
}
