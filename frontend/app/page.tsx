import dynamic from "next/dynamic";
import { PageContainer } from "@/components/shell/page-container";
import { Section } from "@/components/shell/section";
import { SectionBoundary } from "@/components/homepage/section-boundary";
import { HeroSection } from "@/components/homepage/hero-section";
import { CapabilityPillarsSection } from "@/components/homepage/capability-pillars-section";
import { FinalCtaSection } from "@/components/homepage/final-cta-section";

// Below-the-fold sections: still server-rendered into the initial HTML
// (ssr defaults to true), but split into their own chunks so their
// hydration JS isn't part of the bundle the hero has to compete with. See
// M10.10 performance pass notes -- these sections mount immediately today,
// firing showcase data fetches for content no visitor has scrolled to yet.
const TheaterPreviewSection = dynamic(() =>
  import("@/components/homepage/theater-preview-section").then((mod) => mod.TheaterPreviewSection),
);
const GroundingCaseStudySection = dynamic(() =>
  import("@/components/homepage/grounding-case-study-section").then((mod) => mod.GroundingCaseStudySection),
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

/**
 * M10.3: the ARGUS homepage -- an editorial, evidence-driven product
 * narrative built entirely from real, already-accepted incident and
 * evaluation artifacts (REAL-INC-001..005, semantic-grounding evaluation
 * results, model-comparison shadow runs). See lib/homepage/* for the
 * provenance of every presented fact. Each section is wrapped in its own
 * `SectionBoundary` so one section failing to render never takes down the
 * rest of the page (Phase R).
 */
export default function HomePage() {
  return (
    <PageContainer size="wide">
      <SectionBoundary sectionLabel="Hero">
        <HeroSection />
      </SectionBoundary>

      <SectionBoundary sectionLabel="Investigation Theater preview">
        <Section
          heading="Every stage is inspectable"
          description="A restrained preview of the real Investigation Theater -- click a stage to see what REAL-INC-003 actually observed."
        >
          <TheaterPreviewSection />
        </Section>
      </SectionBoundary>

      <SectionBoundary sectionLabel="Semantic grounding case study">
        <Section heading="A valid citation is not proof">
          <GroundingCaseStudySection />
        </Section>
      </SectionBoundary>

      <SectionBoundary sectionLabel="Capability pillars">
        <Section heading="Observe. Reason. Control.">
          <CapabilityPillarsSection />
        </Section>
      </SectionBoundary>

      <SectionBoundary sectionLabel="Fault-class breadth">
        <Section
          heading="Three real fault classes"
          description="Each backed by a live chaos-engineering acceptance run against a real testbed."
        >
          <FaultClassSection />
        </Section>
      </SectionBoundary>

      <SectionBoundary sectionLabel="Engineering evolution">
        <Section heading="An engineering arc, not a demo">
          <EngineeringEvolutionSection />
        </Section>
      </SectionBoundary>

      <SectionBoundary sectionLabel="Model comparison">
        <Section
          heading="Same evidence. Different models."
          description="Production diagnosis runs on Llama 3.3 70B. gpt-oss-120b and GPT-5.5 appear only in bounded shadow-comparison and semantic-judge roles."
        >
          <ModelComparisonSection />
        </Section>
      </SectionBoundary>

      <SectionBoundary sectionLabel="Headline metrics">
        <Section heading="In numbers">
          <HeadlineMetricsSection />
        </Section>
      </SectionBoundary>

      <SectionBoundary sectionLabel="Architecture teaser">
        <Section heading="How an investigation actually runs">
          <ArchitectureTeaserSection />
        </Section>
      </SectionBoundary>

      <SectionBoundary sectionLabel="Final call to action">
        <Section>
          <FinalCtaSection />
        </Section>
      </SectionBoundary>
    </PageContainer>
  );
}
