"""Record non-secret runtime metadata and explicitly assumed pilot costs."""
import hashlib
import importlib.metadata
import json
import platform
import re
import subprocess
from datetime import datetime, timezone
from decimal import Decimal

import httpx

from app.core.config import ROOT, Settings


def main():
    out = ROOT / "results/a4"
    out.mkdir(parents=True, exist_ok=True)
    cfg = Settings()
    with httpx.Client(timeout=30, follow_redirects=True) as client:
        version = client.get(cfg.model_url+"/api/version")
        version.raise_for_status()
        tags = client.get(cfg.model_url+"/api/tags")
        tags.raise_for_status()
        pricing = client.get("https://www.runpod.io/pricing")
        pricing.raise_for_status()
    plain = re.sub(r"<[^>]+>", " ", pricing.text)
    plain = re.sub(r"\s+", " ", plain)
    # Require the observed official published rates before calculating a quote.
    for required in ("0.59", "0.07", "0.10"):
        if required not in plain:
            raise SystemExit("Official pricing changed; inspect the source before updating the assumptions")
    hardware = {}
    if platform.system() == "Windows":
        command = "Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors | ConvertTo-Json"
        hardware = json.loads(subprocess.check_output(["powershell", "-NoProfile", "-Command", command], text=True))
    metadata = {"captured_at": datetime.now(timezone.utc).isoformat(), "platform": platform.platform(),
                "python": platform.python_version(), "hardware": hardware, "ollama": version.json(),
                "models": [{k: m.get(k) for k in ("name", "digest", "size", "details")}
                           for m in tags.json()["models"] if m["name"].startswith("anchor-")],
                "dependencies": {name: importlib.metadata.version(name) for name in
                                 ("fastapi", "streamlit", "numpy", "scipy", "sqlalchemy", "tokenizers", "httpx", "pytest", "ruff")}}
    (out / "environment.json").write_text(json.dumps(metadata, indent=2)+"\n", encoding="utf-8")
    # Quantities are planning assumptions, not purchased resources or observed usage.
    assumptions = {"months": 3, "gpu_hours_per_month": 20, "network_storage_gb": 20, "container_disk_gb": 20,
                   "gpu_hour_usd": "0.59", "network_gb_month_usd": "0.07", "container_gb_month_usd": "0.10"}
    gpu = Decimal(assumptions["gpu_hour_usd"])*assumptions["gpu_hours_per_month"]*assumptions["months"]
    network = Decimal(assumptions["network_gb_month_usd"])*assumptions["network_storage_gb"]*assumptions["months"]
    # Conservative full-month container-disk allowance, not a statement of actual billing.
    disk = Decimal(assumptions["container_gb_month_usd"])*assumptions["container_disk_gb"]*assumptions["months"]
    costs = {"currency": "USD", "checked_at": metadata["captured_at"], "source": "https://www.runpod.io/pricing",
             "source_sha256": hashlib.sha256(pricing.content).hexdigest(),
             "source_note": "Source rates verified on the official pricing page; no account, payment or deployment created",
             "assumptions": assumptions, "gpu_budget": str(gpu), "network_budget": str(network), "container_budget": str(disk),
             "funding_request": str(gpu+network+disk), "purpose": "Proposed limited compute/storage pilot; not money spent or funding awarded",
             "excludes": ["tax", "domain", "backup", "support", "internet", "other paid services"],
             "local_metered_model_api_fee_usd": "0", "local_total_economic_cost_usd": None, "purchased": False}
    (out / "cost_plan.json").write_text(json.dumps(costs, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({"runtime": metadata["ollama"], "hardware": hardware, "cost_plan": costs}, indent=2))


if __name__ == "__main__":
    main()
