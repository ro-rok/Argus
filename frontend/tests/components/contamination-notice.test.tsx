import { readFileSync } from "node:fs";
import { join } from "node:path";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import annotations from "@/lib/contamination.json";
import { ContaminationNotice } from "@/components/incidents/contamination-notice";

describe("ContaminationNotice", () => {
  it("labels an affected recorded run", () => {
    render(<ContaminationNotice incidentId="REAL-INC-003" />);
    expect(screen.getByRole("note")).toHaveTextContent("not an independent successful evaluation");
  });

  it("renders nothing for an unaffected run", () => {
    const { container } = render(<ContaminationNotice incidentId="REAL-INC-001" />);
    expect(container).toBeEmptyDOMElement();
  });

  it("matches the backend annotation file", () => {
    const source = join(process.cwd(), "..", "backend", "evaluations", "annotations", "contamination_v1.json");
    expect(annotations).toEqual(JSON.parse(readFileSync(source, "utf-8")));
  });
});
