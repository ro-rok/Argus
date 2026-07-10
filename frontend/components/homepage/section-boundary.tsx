"use client";

import { Component, type ReactNode } from "react";
import { ErrorState } from "@/components/primitives/states";

interface SectionBoundaryProps {
  children: ReactNode;
  sectionLabel: string;
}

interface SectionBoundaryState {
  hasError: boolean;
}

/** One homepage section failing to render must never take down the rest of
 * the page (Phase R). Renders the existing `ErrorState` primitive, never a
 * raw error/stack trace. */
export class SectionBoundary extends Component<SectionBoundaryProps, SectionBoundaryState> {
  state: SectionBoundaryState = { hasError: false };

  static getDerivedStateFromError(): SectionBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(error: unknown) {
    console.error(`Homepage section "${this.props.sectionLabel}" failed to render:`, error);
  }

  render() {
    if (this.state.hasError) {
      return (
        <ErrorState
          title={`${this.props.sectionLabel} is unavailable`}
          description="This section couldn't be rendered right now. The rest of the page is unaffected."
        />
      );
    }
    return this.props.children;
  }
}
