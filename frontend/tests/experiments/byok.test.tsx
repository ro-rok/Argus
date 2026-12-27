import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BYOK_ENABLED, BYOK_SESSION_LIMIT, ByokJudge, resetByokSessionForTests } from "@/components/experiments/byok-judge";
import type { JudgeRequestDocument } from "@/lib/experiments/types";

const FAKE_KEY = "sk-test-not-a-real-key";
const document_: JudgeRequestDocument = {
  contract_version: "ARGUS_JUDGE_REQUEST_V1",
  default_model: "gpt-6.1-terra",
  allowed_models: ["gpt-6.1-terra", "gpt-6.2-sol", "some-other-model"],
  max_output_tokens: 100,
  response_schema: {},
  requests: [{ field: "failure_mechanism", value: "x", prompt: "judge x" }],
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  resetByokSessionForTests();
  localStorage.clear();
  sessionStorage.clear();
});

const fill = async () => {
  await userEvent.type(screen.getByLabelText("Your OpenAI API key"), FAKE_KEY);
  await userEvent.click(screen.getByRole("checkbox"));
};

describe("bring your own key", () => {
  it("is off unless the deployment enables it", () => {
    expect(BYOK_ENABLED).toBe(false);
  });

  it("needs consent, calls only OpenAI and keeps the key out of storage and URLs", async () => {
    const calls: [string, RequestInit][] = [];
    vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
      calls.push([url, init]);
      return new Response(JSON.stringify({ choices: [{ message: { content: '{"support_status":"unsupported","reason":"no"}' } }] }));
    });
    const logged = vi.spyOn(console, "log");
    render(<ByokJudge document={document_} />);
    const run = screen.getByRole("button", { name: "Judge claims" });
    await userEvent.type(screen.getByLabelText("Your OpenAI API key"), FAKE_KEY);
    expect(run).toBeDisabled();
    await userEvent.click(screen.getByRole("checkbox"));
    expect([...screen.getByLabelText<HTMLSelectElement>("Judge model").options].map((o) => o.value)).toEqual(["gpt-6.1-terra", "gpt-6.2-sol"]);
    await userEvent.click(run);
    expect(await screen.findByText(/unsupported\. no/)).toBeInTheDocument();

    expect(calls.map(([url]) => url)).toEqual(["https://api.openai.com/v1/chat/completions"]);
    expect(String(calls[0][1].body)).not.toContain(FAKE_KEY);
    expect(JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage }) + window.location.href).not.toContain(FAKE_KEY);
    expect(JSON.stringify(logged.mock.calls)).not.toContain(FAKE_KEY);
    logged.mockRestore();

    await userEvent.click(screen.getByRole("button", { name: "Remove key" }));
    expect(screen.getByLabelText("Your OpenAI API key")).toHaveValue("");
    expect(run).toBeDisabled();
  });

  it("reports a refusal without echoing the key, and limits requests per session", async () => {
    vi.stubGlobal("fetch", async () => new Response(`bad key ${FAKE_KEY}`, { status: 401 }));
    render(<ByokJudge document={document_} />);
    await fill();
    for (let i = 0; i < BYOK_SESSION_LIMIT; i += 1) {
      await userEvent.click(screen.getByRole("button", { name: "Judge claims" }));
    }
    expect(screen.getByRole("button", { name: "Judge claims" })).toBeDisabled();
    expect(screen.getByRole("alert")).toHaveTextContent("HTTP 401");
    expect(screen.getByRole("alert")).not.toHaveTextContent(FAKE_KEY);
  }, 30_000);
});
