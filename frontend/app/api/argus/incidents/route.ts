import { proxyJson } from "@/lib/api/proxy";

export const dynamic = "force-dynamic";

export async function GET() {
  return proxyJson("/incidents", { method: "GET" });
}
