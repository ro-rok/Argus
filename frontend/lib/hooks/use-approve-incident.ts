"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { approveIncident } from "@/lib/api/investigations";

/**
 * Human approval is an authoritative backend action -- this mutation is
 * the ONLY code path in the frontend allowed to change approval state. On
 * success it invalidates the incident snapshot query so every consumer
 * re-reads backend-confirmed state; it never optimistically flips local
 * approval/interrupt state before the backend has actually confirmed the
 * transition (no `onMutate` optimistic update is registered).
 */
export function useApproveIncident(incidentId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ decision, reason }: { decision: "approved" | "rejected"; reason: string }) =>
      approveIncident(incidentId, decision, reason),
    onSuccess: (record) => {
      queryClient.setQueryData(["incident", incidentId], record);
      queryClient.invalidateQueries({ queryKey: ["incident", incidentId] });
    },
  });
}
