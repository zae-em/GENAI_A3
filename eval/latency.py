"""Measure real HTTP end-to-end latency, retaining failed requests in denominators."""
import json
import time

import httpx

from eval.common import arguments, dataset, runtime, save
from eval.metrics import latency, rate


def main():
    parser = arguments("Measure the running /chat endpoint on checked fictional requests")
    parser.add_argument("--user", default="demo")
    parser.add_argument("--cloud-price-record", help="JSON with source_url, checked_at, gpu_usd_per_hour")
    args = parser.parse_args()
    items, manifest = dataset(args.data, args.development)
    if not args.development and len(items) < 50:
        parser.error("Final latency measurement needs at least 50 requests")
    settings, _, _, _ = runtime()
    prices = json.loads(open(args.cloud_price_record, encoding="utf-8").read()) if args.cloud_price_record else None
    if prices and not all(prices.get(k) is not None for k in ["source_url", "checked_at", "gpu_usd_per_hour"]):
        parser.error("Cloud estimate needs a researched, dated price record")
    rows = []
    with httpx.Client(timeout=settings.model_timeout_seconds * 3) as client:
        for item in items:
            start = time.perf_counter()
            try:
                response = client.post(settings.api_url + "/chat", headers={"X-API-Key": settings.api_key, "X-User-ID": args.user},
                    json={"text": item.get("request", item.get("text")), "language": item["language"], "channel": "web"})
                body = response.json()
                ok = response.is_success
                fallback = bool(body.get("needs_clarification")) or not ok
                code = response.status_code
            except (httpx.HTTPError, ValueError):
                ok, fallback, code = False, True, None
            elapsed = (time.perf_counter()-start)*1000
            rows.append({"id": item["id"], "language": item["language"], "latency_ms": elapsed,
                "ok": ok, "fallback": fallback, "http_status": code,
                "local_model_api_usd": 0,
                "cloud_equivalent_usd_estimate": prices["gpu_usd_per_hour"]*elapsed/1000/3600 if prices else None})
    summary = {"end_to_end": latency([r["latency_ms"] for r in rows]),
        "failure_rate": rate([not r["ok"] for r in rows]), "fallback_rate": rate([r["fallback"] for r in rows]),
        "cost_note": "Local model API fee is zero; electricity, equipment and internet are not measured.",
        "cloud_price_record": prices,
        "scope": "HTTP /chat timing includes extraction and planning. ModelCall logs hold per-component tokens and timings. Telegram network delivery is a separate integration measurement."}
    save(args.out, summary, rows, manifest, settings)

if __name__ == "__main__":
    main()
