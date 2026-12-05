import { env } from "cloudflare:workers";
import rawBatch from "../../data/review-batch.json";
import type { Batch } from "@/lib/review-contracts";
import { authenticate, getState, ReviewError, submit } from "@/lib/review-service";

const batch = rawBatch as unknown as Batch;
export const dynamic = "force-dynamic";
function response(data: unknown, status=200) {
  return Response.json(data, { status, headers: { "Cache-Control": "private, no-store", "Vary": "Authorization", "Referrer-Policy": "no-referrer" } });
}
async function handle(request: Request, save: boolean) {
  try {
    if (!env.DB) throw new ReviewError(503, "Cloud review storage is not available yet.");
    const member = await authenticate(request, env.REVIEW_TOKEN_HASHES, batch);
    if (save) {
      const text = await request.text();
      if (text.length > 16_000) throw new ReviewError(413, "This response is too large.");
      let data: unknown;
      try { data = JSON.parse(text); } catch { throw new ReviewError(400, "The response could not be read. Please retry."); }
      await submit(env.DB, batch, member, data);
    }
    return response(await getState(env.DB, batch, member));
  } catch (error) {
    if (error instanceof ReviewError) return response({ error: error.message }, error.status);
    console.error("Review storage request failed", error instanceof Error ? error.name : "unknown");
    return response({ error: "The response was not confirmed saved. Retry when the connection is back." }, 503);
  }
}
export const GET = (request: Request) => handle(request, false);
export const POST = (request: Request) => handle(request, true);
