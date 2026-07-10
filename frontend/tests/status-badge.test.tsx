import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { StatusBadge } from "@/components/status/status-badge";

describe("StatusBadge", () => {
  it("renders the canonical label for a known status", () => {
    render(<StatusBadge status="supported" />);
    expect(screen.getByRole("status")).toHaveTextContent("Supported");
  });

  it("renders a custom label override", () => {
    render(<StatusBadge status="supported" label="Custom label" />);
    expect(screen.getByRole("status")).toHaveTextContent("Custom label");
  });

  it("never throws for an unrecognized status and renders the raw string as a fallback label", () => {
    expect(() => render(<StatusBadge status="a_status_no_one_defined" />)).not.toThrow();
    expect(screen.getByRole("status")).toHaveTextContent("a_status_no_one_defined");
  });

  it("applies the failed semantic color class for a failed status", () => {
    render(<StatusBadge status="failed" />);
    expect(screen.getByRole("status").className).toContain("semantic-failed");
  });

  it("applies the unavailable (gray) semantic color class for an unrecognized status, never a positive color", () => {
    render(<StatusBadge status="mystery_status" />);
    const className = screen.getByRole("status").className;
    expect(className).toContain("semantic-unavailable");
    expect(className).not.toContain("semantic-supported");
  });
});
