import { PageContainer } from "@/components/shell/page-container";
import { Section } from "@/components/shell/section";
import { SectionBoundary } from "@/components/homepage/section-boundary";
import { HeroSection } from "@/components/homepage/hero-section";
import { TheaterPreviewSection } from "@/components/homepage/theater-preview-section";
import { GroundingCaseStudySection } from "@/components/homepage/grounding-case-study-section";
import { CapabilityPillarsSection } from "@/components/homepage/capability-pillars-section";
import { FaultClassSection } from "@/components/homepage/fault-class-section";
import { EngineeringEvolutionSection } from "@/components/homepage/engineering-evolution-section";
import { ModelComparisonSection } from "@/components/homepage/model-comparison-section";
import { HeadlineMetricsSection } from "@/components/homepage/headline-metrics-section";
import { ArchitectureTeaserSection } from "@/components/homepage/architecture-teaser-section";
import { FinalCtaSection } from "@/components/homepage/final-cta-section";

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
