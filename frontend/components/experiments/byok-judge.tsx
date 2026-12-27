"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import type { JudgeRequestDocument } from "@/lib/experiments/types";
import { fieldLabel } from "./verdict";

export const BYOK_ENABLED = process.env.NEXT_PUBLIC_ARGUS_BYOK_ENABLED === "true";
export const BYOK_MODELS = ["gpt-6.1-terra", "gpt-6.2-sol"];
export const BYOK_SESSION_LIMIT = 20;
const ENDPOINT = "https://api.openai.com/v1/chat/completions";

let requestsThisSession = 0;
export const resetByokSessionForTests = () => {
  requestsThisSession = 0;
};

interface Judgment {
  field: string;
  status: string;
  reason: string;
}

/**
 * Optional semantic judgment with the viewer's own OpenAI key. The request goes
 * from this browser straight to OpenAI. The key lives only in this component's
 * memory: it is not stored, logged, put in a URL or sent to any ARGUS server.
 */
export function ByokJudge({ document }: { document: JudgeRequestDocument }) {
  const models = BYOK_MODELS.filter((m) => document.allowed_models.includes(m));
  const [key, setKey] = useState("");
  const [model, setModel] = useState(models[0] ?? "");
  const [agreed, setAgreed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<Judgment[]>([]);
  const tooMany = document.requests.length > BYOK_SESSION_LIMIT - requestsThisSession;

  async function run() {
    setBusy(true);
    setError(null);
    setResults([]);
    try {
      for (const request of document.requests) {
        if (requestsThisSession >= BYOK_SESSION_LIMIT) throw new Error("This session's request limit is used up.");
        requestsThisSession += 1;
        const response = await fetch(ENDPOINT, {
          method: "POST",
          headers: { Authorization: `Bearer ${key.trim()}`, "Content-Type": "application/json" },
          credentials: "omit",
          referrerPolicy: "no-referrer",
          body: JSON.stringify({
            model,
            store: false,
            max_completion_tokens: document.max_output_tokens,
            messages: [{ role: "user", content: request.prompt }],
            response_format: { type: "json_schema", json_schema: { name: "judgment", strict: true, schema: document.response_schema } },
          }),
        });
        if (!response.ok) throw new Error(`OpenAI refused the request (HTTP ${response.status}).`);
        const body = await response.json();
        const answer = JSON.parse(body.choices[0].message.content);
        setResults((current) => [...current, { field: request.field, status: String(answer.support_status), reason: String(answer.reason) }]);
      }
    } catch (cause) {
      // Deliberately not the raw error object: nothing here may carry the key.
      setError(cause instanceof Error && cause.message.length < 200 ? cause.message : "The request failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-label="Judge with your own OpenAI key" className="flex flex-col gap-3 border-l-2 border-semantic-human bg-surface-annotation py-3 pr-3 pl-4">
      <h3 className="text-sm font-medium text-text-primary">Judge the open claims with your own OpenAI key</h3>
      <p className="text-xs text-text-secondary">
        Sends {document.requests.length} requests, containing the cited telemetry shown here, from your browser to OpenAI. Your
        account is charged. The key stays in this page&apos;s memory and is gone when you leave or remove it.
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <input
          type="password"
          autoComplete="off"
          spellCheck={false}
          aria-label="Your OpenAI API key"
          placeholder="Your OpenAI API key"
          value={key}
          onChange={(e) => setKey(e.target.value)}
          className="w-64 rounded-sm border border-rule-standard bg-surface-field px-2 py-1 font-mono text-xs text-text-primary"
        />
        <select aria-label="Judge model" value={model} onChange={(e) => setModel(e.target.value)} className="rounded-sm border border-rule-standard bg-surface-field px-2 py-1 text-xs text-text-primary">
          {models.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
        <Button variant="outline" size="sm" disabled={!key} onClick={() => { setKey(""); setAgreed(false); }}>
          Remove key
        </Button>
      </div>
      <label className="flex items-start gap-2 text-xs text-text-secondary">
        <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
        Send this incident data to OpenAI and charge my account
      </label>
      <div>
        <Button size="sm" disabled={!key.trim() || !agreed || !model || busy || tooMany} onClick={run}>
          {busy ? "Judging" : "Judge claims"}
        </Button>
        {tooMany ? <span className="ml-3 text-xs text-text-muted">This session&apos;s request limit is used up.</span> : null}
      </div>
      {error ? <p role="alert" className="text-xs text-semantic-failed">{error}</p> : null}
      {results.length ? (
        <ul className="flex flex-col gap-1 text-xs text-text-secondary">
          {results.map((r) => (
            <li key={r.field}>
              <strong className="font-medium text-text-primary">{fieldLabel(r.field)}:</strong> {r.status.replace(/_/g, " ")}. {r.reason}
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
