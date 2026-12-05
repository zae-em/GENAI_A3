import { env } from "cloudflare:workers";
import { sha256 } from "@/lib/review-service";

export const dynamic = "force-dynamic";
export async function GET(request: Request) {
  const token = request.headers.get("Authorization")?.match(/^Bearer (.+)$/)?.[1];
  if (!token || !env.REVIEW_EXPORT_HASH || await sha256(token) !== env.REVIEW_EXPORT_HASH)
    return Response.json({ error: "Export access required" }, { status: 401 });
  if (!env.DB) return Response.json({ error: "Storage unavailable" }, { status: 503 });
  const rows = await env.DB.prepare("SELECT * FROM review_events ORDER BY rowid LIMIT 5001").all();
  if (rows.results.length > 5000) return Response.json({ error: "Use the database viewer to export the larger review history" }, { status: 409 });
  return Response.json({ events: rows.results, generated_at: new Date().toISOString() }, {
    headers: { "Cache-Control": "no-store", "Referrer-Policy": "no-referrer" },
  });
}
