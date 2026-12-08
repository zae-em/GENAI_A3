"""Acquire only the approved, pinned EAL development subset and verify every Git blob."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "publication/pilot_v1/acquisition_plan.json"
DEST = ROOT / "third_party/eal_development"


def acquire(row, commit):
    relative = Path(row["path"])
    target = DEST / relative
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Unsafe source path")
    url = f"https://raw.githubusercontent.com/tommasocerruti/eal-bench/{commit}/{quote(row['path'])}"
    if target.exists():
        body = target.read_bytes()
    else:
        with urlopen(Request(url, headers={"User-Agent": "Anchor-approved-development-acquisition"}),
                     timeout=45) as response:
            body = response.read(row["size"]+1)
    git_blob = hashlib.sha1(f"blob {len(body)}\0".encode()+body).hexdigest()
    if len(body) != row["size"] or git_blob != row["sha"]:
        raise ValueError(f"Source mismatch: {row['path']}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        with target.open("xb") as handle:
            handle.write(body)
    return {"path": row["path"], "url": url, "size_bytes": len(body),
            "git_blob": git_blob, "sha256": hashlib.sha256(body).hexdigest()}


def main():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    rows = plan["selected_files"]
    report_path = ROOT / "publication/pilot_v1/acquisition.json"
    if report_path.exists():
        previous = json.loads(report_path.read_text(encoding="utf-8"))
        if previous["commit"] != plan["commit"]:
            raise ValueError("An acquisition cannot silently change revision")
    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(lambda row: acquire(row, plan["commit"]), rows))
    supplemental_path = ROOT / "publication/pilot_v1/supplemental_reference_code.json"
    supplements = []
    if supplemental_path.exists():
        supplemental = json.loads(supplemental_path.read_text(encoding="utf-8"))
        if supplemental["commit"] != plan["commit"]:
            raise ValueError("Supplemental reference code uses a different revision")
        for row in supplemental["files"]:
            checked = acquire({"path": row["path"], "size": row["size_bytes"], "sha": row["git_blob"]},
                              plan["commit"])
            if checked["sha256"] != row["sha256"]:
                raise ValueError("Supplemental reference hash differs")
            supplements.append(checked)
    report = {"acquired_at": datetime.now(ZoneInfo("Asia/Karachi")).isoformat(),
              "authorization": "Owner explicitly answered: Allow the EAL-Bench development download",
              "source": "https://github.com/tommasocerruti/eal-bench", "commit": plan["commit"],
              "licence": "Apache-2.0; upstream source files preserved without modification",
              "destination": str(DEST.relative_to(ROOT)), "files": records,
              "file_count": len(records), "size_bytes": sum(row["size_bytes"] for row in records),
              "benchmark_test_dataset_downloaded": False, "model_downloaded": False,
              "paid_api_called": False}
    if not report_path.exists():
        report_path.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8", newline="\n")
    summary = {key: report[key] for key in ("commit", "file_count", "size_bytes", "destination", "paid_api_called")}
    summary["verified_supplemental_reference_files"] = len(supplements)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
