"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { startInvestigation, type StartInvestigationRequest } from "@/lib/api/investigations";

export function useStartInvestigation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (request: StartInvestigationRequest) => startInvestigation(request),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["incidents"] });
    },
  });
}
