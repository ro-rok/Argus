import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CommandPalette } from "@/components/navigation/command-palette";
import { usePresentationModeStore, __resetHydrationBootstrapForTests } from "@/stores/presentation-mode";

const pushMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock }),
}));

describe("CommandPalette", () => {
  beforeEach(() => {
    pushMock.mockClear();
    localStorage.clear();
    usePresentationModeStore.setState({ mode: "story", hasHydrated: false });
    __resetHydrationBootstrapForTests();
  });

  it("is closed by default", () => {
    render(<CommandPalette />);
    expect(screen.queryByPlaceholderText(/type a command/i)).not.toBeInTheDocument();
  });

  it("opens with the trigger button and is keyboard/screen-reader friendly (accessible dialog title)", async () => {
    const user = userEvent.setup();
    render(<CommandPalette />);
    await user.click(screen.getByRole("button", { name: /open command palette/i }));
    expect(await screen.findByText("Command palette")).toBeInTheDocument();
  });

  it("opens via Cmd+K / Ctrl+K", async () => {
    render(<CommandPalette />);
    const user = userEvent.setup();
    await user.keyboard("{Control>}k{/Control}");
    expect(await screen.findByPlaceholderText(/type a command/i)).toBeInTheDocument();
  });

  it("navigates to a route when a command is selected", async () => {
    const user = userEvent.setup();
    render(<CommandPalette />);
    await user.keyboard("{Control>}k{/Control}");
    const incidentsItem = await screen.findByText("Open Incidents");
    await user.click(incidentsItem);
    await waitFor(() => expect(pushMock).toHaveBeenCalledWith("/incidents"));
  });

  it("closes after selecting a command", async () => {
    const user = userEvent.setup();
    render(<CommandPalette />);
    await user.keyboard("{Control>}k{/Control}");
    const item = await screen.findByText("Open Lab");
    await user.click(item);
    await waitFor(() => {
      expect(screen.queryByPlaceholderText(/type a command/i)).not.toBeInTheDocument();
    });
  });

  it("only lists real, present-tense navigation/preference commands -- no fake incident entries", async () => {
    const user = userEvent.setup();
    render(<CommandPalette />);
    await user.keyboard("{Control>}k{/Control}");
    await screen.findByPlaceholderText(/type a command/i);
    expect(screen.queryByText(/REAL-INC/i)).not.toBeInTheDocument();
  });
});
