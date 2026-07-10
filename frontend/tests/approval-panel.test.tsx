import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ApprovalPanel } from "@/components/theater/approval-panel";
import { unavailable, available, type ApprovalPresentation } from "@/lib/investigation/projection-types";

describe("ApprovalPanel", () => {
  it("renders an honest unavailable state when the investigation never reached an approval gate", () => {
    render(<ApprovalPanel approval={unavailable("This investigation has not reached a human-approval gate.")} approvalMutationSupported />);
    expect(screen.getByText("This investigation has not reached a human-approval gate.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
  });

  it("renders Approve/Reject controls and calls the mutation handler for a live, unresolved approval gate", async () => {
    const user = userEvent.setup();
    const onApprove = vi.fn();
    const pending: ApprovalPresentation = {
      required: true,
      resolved: false,
      decision: null,
      reason: null,
      hypothesisExcerpt: "payment-service is degraded",
      proposedAction: { type: "restart_pod" },
      recoveryCriteria: null,
    };
    render(
      <ApprovalPanel
        approval={available(pending)}
        approvalMutationSupported
        mutation={{ onApprove, isPending: false, errorMessage: null }}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Approve" }));
    expect(onApprove).toHaveBeenCalledWith("approved", "");
  });

  it("never renders mutation controls when approvalMutationSupported is false, even if a mutation handler is supplied", () => {
    const pending: ApprovalPresentation = {
      required: true,
      resolved: false,
      decision: null,
      reason: null,
      hypothesisExcerpt: null,
      proposedAction: null,
      recoveryCriteria: null,
    };
    render(
      <ApprovalPanel
        approval={available(pending)}
        approvalMutationSupported={false}
        mutation={{ onApprove: vi.fn(), isPending: false, errorMessage: null }}
      />,
    );
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
    expect(screen.getByText(/read-only historical replay/i)).toBeInTheDocument();
  });

  it("renders the decision but never fabricates reason text the backend does not expose", () => {
    const resolved: ApprovalPresentation = {
      required: true,
      resolved: true,
      decision: "approved",
      reason: null,
      hypothesisExcerpt: null,
      proposedAction: null,
      recoveryCriteria: null,
    };
    render(<ApprovalPanel approval={available(resolved)} approvalMutationSupported />);
    expect(screen.getByText(/Decision: approved/)).toBeInTheDocument();
    expect(screen.getByText(/not exposed by the current API contract/i)).toBeInTheDocument();
  });
});
