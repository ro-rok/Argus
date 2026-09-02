"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { UnavailableState } from "@/components/status/unavailable-state";
import { useStartInvestigation } from "@/lib/hooks/use-start-investigation";
import { useBackendHealth } from "@/lib/hooks/use-backend-health";
import { useIncidentCorpus } from "@/lib/hooks/use-incident-corpus";
import { findRelatedReplay, isRelatedReplayEligible } from "@/lib/incidents/related-replay";
import { isApiBaseUrlConfigured } from "@/lib/env/client";
import { InvestigationApiError } from "@/lib/api/investigations";

/** Maps the real backend status code onto honest, specific copy instead of
 * a single generic failure message, per M10.8 Phase O (tightened in the
 * M10.8 correction pass): 409 (duplicate incident id) keeps the backend's
 * own conflict detail; 502 (`lib/api/proxy.ts` could not reach the backend
 * process/proxy target at all) and 503 (`app/api/routes/alerts.py`'s own
 * investigation queue could not accept the investigation) are two distinct,
 * honest failures, not one collapsed "queue" message, since they name
 * different unavailable systems; anything else falls back to the backend's
 * own detail text, never fabricated. */
function submissionErrorCopy(error: unknown): string {
  if (!(error instanceof InvestigationApiError)) return "Failed to submit this alert.";
  if (error.status === 409) return error.message;
  if (error.status === 502) return "Live investigation service could not be reached right now.";
  if (error.status === 503) return "The investigation queue could not be reached right now.";
  return error.message;
}

export function StartInvestigationForm() {
  const router = useRouter();
  const mutation = useStartInvestigation();
  const backendHealth = useBackendHealth();
  const corpus = useIncidentCorpus();

  const [alertText, setAlertText] = useState("");
  const [service, setService] = useState("");
  const [symptomsText, setSymptomsText] = useState("");
  const [incidentId, setIncidentId] = useState("");
  const [touched, setTouched] = useState({ alertText: false, service: false });

  if (!isApiBaseUrlConfigured()) {
    return <UnavailableState reason="The ARGUS backend is not configured for this deployment, so a live investigation cannot be submitted." />;
  }

  const symptoms = symptomsText
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);

  const alertTextError = alertText.trim().length === 0 ? "Alert text is required." : null;
  const serviceError = service.trim().length === 0 ? "Service is required." : null;

  const relatedReplay = mutation.isError && isRelatedReplayEligible(mutation.error) && service.trim() ? findRelatedReplay(service, corpus.results) : null;

  return (
    <div className="flex flex-col gap-4">
      {backendHealth.state === "unavailable" ? (
        // A confirmed "unavailable" health probe (not merely "checking" or
        // "unknown", neither of which is proof of anything) is a real,
        // honest signal worth showing up front (Phase M). The form itself
        // stays fully usable below it rather than disappearing out from
        // under a user mid-submission: the health poll can be stale in
        // either direction, so the actual submission attempt remains the
        // authoritative check, not this advisory banner.
        <div className="flex flex-col gap-2 border-l-2 border-rule-emphasized bg-surface-annotation px-3 py-3">
          <UnavailableState variant="inline" reason="Live investigation is temporarily unavailable. Accepted investigation replays remain available." />
          <Link href="/incidents" className="text-sm font-medium text-text-primary underline underline-offset-4">
            Browse accepted investigations
          </Link>
        </div>
      ) : null}

      <form
        className="flex flex-col gap-4"
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          setTouched({ alertText: true, service: true });
          if (alertTextError || serviceError) return;
          mutation.mutate(
            {
              alert_text: alertText.trim(),
              service: service.trim(),
              symptoms,
              ...(incidentId.trim() ? { incident_id: incidentId.trim() } : {}),
            },
            {
              onSuccess: (response) => {
                router.push(`/investigate/${encodeURIComponent(response.incident_id)}`);
              },
            },
          );
        }}
      >
        <label className="flex flex-col gap-1.5 text-sm">
          <span className="font-medium text-text-primary">
            Service <span className="font-normal text-text-muted">(required)</span>
          </span>
          <Input
            value={service}
            onChange={(event) => setService(event.target.value)}
            onBlur={() => setTouched((prev) => ({ ...prev, service: true }))}
            placeholder="checkout-service"
            aria-invalid={touched.service && Boolean(serviceError)}
            aria-describedby={serviceError ? "service-error" : undefined}
          />
          {touched.service && serviceError ? (
            <span id="service-error" className="text-xs text-semantic-failed">
              {serviceError}
            </span>
          ) : null}
        </label>

        <label className="flex flex-col gap-1.5 text-sm">
          <span className="font-medium text-text-primary">
            Alert text <span className="font-normal text-text-muted">(required)</span>
          </span>
          <Textarea
            value={alertText}
            onChange={(event) => setAlertText(event.target.value)}
            onBlur={() => setTouched((prev) => ({ ...prev, alertText: true }))}
            placeholder="PagerDuty P1: checkout-service 5xx rate above threshold"
            rows={4}
            aria-invalid={touched.alertText && Boolean(alertTextError)}
            aria-describedby={alertTextError ? "alert-text-error" : undefined}
          />
          {touched.alertText && alertTextError ? (
            <span id="alert-text-error" className="text-xs text-semantic-failed">
              {alertTextError}
            </span>
          ) : null}
        </label>

        <label className="flex flex-col gap-1.5 text-sm">
          <span className="font-medium text-text-primary">
            Symptoms <span className="font-normal text-text-muted">(one per line, optional)</span>
          </span>
          <Textarea value={symptomsText} onChange={(event) => setSymptomsText(event.target.value)} rows={3} />
        </label>

        <details className="text-sm">
          <summary className="cursor-pointer font-medium text-text-primary">Advanced (optional)</summary>
          <label className="mt-2 flex flex-col gap-1.5">
            <span className="font-medium text-text-primary">
              Custom incident ID <span className="font-normal text-text-muted">(auto-generated if left blank)</span>
            </span>
            <Input value={incidentId} onChange={(event) => setIncidentId(event.target.value)} placeholder="INC-2026-0711-01" />
          </label>
        </details>

        <div className="flex flex-col gap-3">
          <div className="flex items-center gap-3">
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? "Submitting…" : "Start investigation"}
            </Button>
          </div>
          {mutation.isError ? (
            <div className="flex flex-col gap-2">
              <UnavailableState variant="inline" reason={submissionErrorCopy(mutation.error)} />
              {relatedReplay?.available ? (
                <p className="text-sm text-text-secondary">
                  Explore a related accepted investigation:{" "}
                  <Link href={relatedReplay.value.href} className="font-medium text-text-primary underline underline-offset-4">
                    {relatedReplay.value.incidentId}
                  </Link>{" "}
                  (same recorded service)
                </p>
              ) : null}
            </div>
          ) : null}
        </div>
      </form>
    </div>
  );
}
