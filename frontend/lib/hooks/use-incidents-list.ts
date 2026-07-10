"use client";

import { useQuery } from "@tanstack/react-query";
import { listIncidents } from "@/lib/api/investigations";

export function useIncidentsList() {
  return useQuery({
    queryKey: ["incidents"],
    queryFn: listIncidents,
    staleTime: 15_000,
  });
}
