import { proxySse } from "@/lib/api/proxy";

export const dynamic = "force-dynamic";

export async function GET(request: Request, { params }: { params: Promise<{ incidentId: string }> }) {
  const { incidentId } = await params;
  return proxySse(`/incidents/${encodeURIComponent(incidentId)}/events`, request);
}
