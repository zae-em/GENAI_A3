"""Recompute proposal estimates from researched prices and explicit usage assumptions."""
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]


def calculate():
    raw = json.loads((ROOT / "proposal/cost_inputs.json").read_text())
    cloud = raw["optional_cloud_scenario"]
    gpu = Decimal(cloud["gpu_hours_per_month_assumption"]) * Decimal(cloud["gpu_usd_per_hour"])
    storage = Decimal(cloud["network_volume_gb_assumption"]) * Decimal(cloud["network_volume_usd_per_gb_month"])
    now = datetime.now(ZoneInfo("Asia/Karachi"))
    market = json.loads((ROOT / "proposal/market_inputs.json").read_text(encoding="utf-8"))
    return {"calculated_at": now.isoformat(), "price_inputs": raw,
            "cloud_gpu_monthly_usd": str(gpu.quantize(Decimal(".01"))),
            "cloud_network_volume_monthly_usd": str(storage.quantize(Decimal(".01"))),
            "cloud_listed_subtotal_usd": str((gpu+storage).quantize(Decimal(".01"))),
            "cloud_total_cost": None, "market_inputs": market,
            "market_establishments_formatted": f"{market['establishments']:,}",
            "prices_are_current_day": raw["prices_checked_on"] == now.date().isoformat(),
            "mrl_2026_event_has_passed": now.date() > datetime.fromisoformat("2026-10-28").date()}


if __name__ == "__main__":
    output = ROOT / "results/costs.json"
    output.write_text(json.dumps(calculate(), indent=2) + "\n", encoding="utf-8", newline="\n")
    print(output)
