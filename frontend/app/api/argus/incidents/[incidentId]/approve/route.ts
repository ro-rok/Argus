import { proxyJson } from "@/lib/api/proxy";

export const dynamic = "force-dynamic";

export async function POST(request: Request, { params }: { params: Promise<{ incidentId: string }> }) {
  const { incidentId } = await params;
  const body = await request.json();
  return proxyJson(`/incidents/${encodeURIComponent(incidentId)}/approve`, { method: "POST", body });
}
