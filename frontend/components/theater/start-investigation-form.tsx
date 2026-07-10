"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { UnavailableState } from "@/components/status/unavailable-state";
import { useStartInvestigation } from "@/lib/hooks/use-start-investigation";
import { isApiBaseUrlConfigured } from "@/lib/env/client";
import { InvestigationApiError } from "@/lib/api/investigations";

export function StartInvestigationForm() {
  const router = useRouter();
  const mutation = useStartInvestigation();
  const [alertText, setAlertText] = useState("");
  const [service, setService] = useState("");
  const [symptomsText, setSymptomsText] = useState("");

  if (!isApiBaseUrlConfigured()) {
    return <UnavailableState reason="The ARGUS backend is not configured for this deployment, so a live investigation cannot be submitted." />;
  }

  const symptoms = symptomsText
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);

  const canSubmit = alertText.trim().length > 0 && service.trim().length > 0 && !mutation.isPending;

  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        mutation.mutate(
          { alert_text: alertText.trim(), service: service.trim(), symptoms },
          {
            onSuccess: (response) => {
              router.push(`/investigate/${encodeURIComponent(response.incident_id)}`);
            },
          },
        );
      }}
    >
      <label className="flex flex-col gap-1.5 text-sm">
        <span className="font-medium text-text-primary">Service</span>
        <Input value={service} onChange={(event) => setService(event.target.value)} placeholder="checkout-service" required />
      </label>

      <label className="flex flex-col gap-1.5 text-sm">
        <span className="font-medium text-text-primary">Alert text</span>
        <Textarea
          value={alertText}
          onChange={(event) => setAlertText(event.target.value)}
          placeholder="PagerDuty P1: checkout-service 5xx rate above threshold"
          rows={4}
          required
        />
      </label>

      <label className="flex flex-col gap-1.5 text-sm">
        <span className="font-medium text-text-primary">Symptoms (one per line, optional)</span>
        <Textarea value={symptomsText} onChange={(event) => setSymptomsText(event.target.value)} rows={3} />
      </label>

      <div className="flex items-center gap-3">
        <Button type="submit" disabled={!canSubmit}>
          {mutation.isPending ? "Submitting…" : "Start investigation"}
        </Button>
        {mutation.isError ? (
          <UnavailableState
            variant="inline"
            reason={mutation.error instanceof InvestigationApiError ? mutation.error.message : "Failed to submit this alert."}
          />
        ) : null}
      </div>
    </form>
  );
}
