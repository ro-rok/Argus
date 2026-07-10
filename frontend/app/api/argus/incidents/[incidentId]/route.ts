import { proxyJson } from "@/lib/api/proxy";

export const dynamic = "force-dynamic";

export async function GET(_request: Request, { params }: { params: Promise<{ incidentId: string }> }) {
  const { incidentId } = await params;
  return proxyJson(`/incidents/${encodeURIComponent(incidentId)}`, { method: "GET" });
}
