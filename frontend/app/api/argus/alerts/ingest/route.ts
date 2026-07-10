import { proxyJson } from "@/lib/api/proxy";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await request.json();
  return proxyJson("/alerts/ingest", { method: "POST", body });
}
