"""Inspect official publication-source metadata without downloading any dataset."""
import argparse
import hashlib
import html
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "publication"


def metadata(url):
    request = Request(url, headers={"User-Agent": "Anchor-publication-metadata-audit"})
    with urlopen(request, timeout=25) as response:
        body = response.read()
    return json.loads(body), hashlib.sha256(body).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render-only", action="store_true", help="Use the saved metadata; no network requests")
    args = parser.parse_args()
    if args.render_only:
        report = json.loads((OUT / "source_audit.json").read_text(encoding="utf-8"))
        render_plan(report["datasets"])
        return
    records = []
    for dataset in ("ai-hyz/MemoryAgentBench", "xiaowu0162/longmemeval-cleaned"):
        info_url = "https://huggingface.co/api/datasets/"+dataset
        files_url = info_url+"/tree/main"+("/data" if dataset.startswith("ai-hyz/") else "")
        try:
            info, info_hash = metadata(info_url)
            files, files_hash = metadata(files_url)
            records.append({"dataset": dataset, "info_url": info_url, "files_url": files_url,
                            "revision": info.get("sha"), "card_licence": info.get("cardData", {}).get("license"),
                            "metadata_sha256": {"info": info_hash, "files": files_hash},
                            "files": [{"path": row["path"], "size_bytes": row.get("size"), "type": row["type"]}
                                      for row in files], "dataset_file_bytes_downloaded": False})
        except Exception as exc:
            records.append({"dataset": dataset, "error_class": type(exc).__name__, "error": str(exc)})
    repository = "https://api.github.com/repos/VulcanLab/Memory-Rebirth-Attack/commits/main"
    try:
        value, digest = metadata(repository)
        repo = {"source": repository, "commit": value["sha"], "url": value["html_url"],
                "metadata_sha256": digest, "repository_cloned": False}
    except Exception as exc:
        repo = {"source": repository, "error_class": type(exc).__name__, "error": str(exc)}
    report = {"checked_at": datetime.now(timezone.utc).isoformat(),
              "operation": "Official JSON metadata only; no dataset/model file download or inference",
              "datasets": records, "reference_repository": repo}
    (OUT / "source_audit.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    render_plan(records, metadata_written=True)


def render_plan(records, metadata_written=False):
    plan = json.loads((OUT / "research_plan.json").read_text(encoding="utf-8"))
    sources = json.loads((OUT / "sources.json").read_text(encoding="utf-8"))
    esc = html.escape
    rows = "".join("<tr><td>"+esc(row["title"])+"</td><td>"+esc(row.get("fit", row.get("relevance", "")))
                   +"</td><td><a href='"+esc(row["url"])+"'>Opened source</a></td></tr>"
                   for row in sources["sources"])
    stages = "".join("<li><b>"+esc(row["stage"])+"</b>: "+esc(row["status"])+". "
                     +esc(row["deliverable"])+".</li>" for row in plan["workstreams"])
    body = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Anchor independent paper plan</title><style>body{font:17px/1.6 Arial,sans-serif;background:#f5f8f7;color:#193b34;margin:0}main{max-width:1050px;margin:35px auto;padding:28px;background:white}h1{font-size:34px;line-height:1.2}.box{padding:18px;background:#edf5f1;border-left:5px solid #19745e}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:12px;text-align:left;vertical-align:top;border-bottom:1px solid #d9e3df}th{background:#193b34;color:white}a{color:#166b58}li{margin:10px 0}</style><main>"""
    body += "<h1>Anchor: independent research paper</h1><p>Team: Zaeem, Abdullah and Musa. University grading and supervisor involvement have ended.</p>"
    body += "<div class='box'><b>Latest verdict</b><p>Substantial prior-work overlap was found. Proceed only with a justified replication/extension pilot. No new results or confirmed field-wide novelty.</p><p><a href='PUBLICATION_VERDICT.html'>Read the focused literature verdict</a>.</p><b>Working question</b><p>"+esc(plan["plain_language_question"])+"</p></div>"
    body += "<p><b>Working title:</b> "+esc(plan["working_title"])+"</p><p>"+esc(plan["candidate_gap"])+"</p>"
    body += "<p>English is the proposed primary language. New language extensions, live email/calendar and production hosting are outside the primary paper plan.</p>"
    body += "<h2>Dataset strategy</h2><p>"+esc(plan["data_strategy"]["primary_candidate"])+"</p><p>"+esc(plan["data_strategy"]["secondary_candidate"])+"</p>"
    body += "<p>"+esc(plan["data_strategy"]["remaining_authoring"])+"</p><p>"+esc(plan["data_strategy"]["downloads"])+"</p>"
    body += "<h2>Opened sources and fit</h2><table><tr><th>Source</th><th>Why it matters</th><th>Evidence</th></tr>"+rows+"</table>"
    body += "<h2>What happens next</h2><ol>"+stages+"</ol><p>"+esc(plan["progress_updates"])+"</p>"
    body += "<p>Machine-readable detail: <a href='STATE.json'>current state</a>, <a href='research_plan.json'>plan</a>, <a href='sources.json'>source notes</a>, <a href='source_audit.json'>metadata audit</a>.</p></main></html>"
    (OUT / "RESEARCH_PLAN.html").write_text(body, encoding="utf-8", newline="\n")
    selected = next((row for dataset in records for row in dataset.get("files", [])
                     if row["path"].endswith("Conflict_Resolution-00000-of-00001.parquet")), None)
    print(json.dumps({"metadata_audit_written": metadata_written, "report": "publication/RESEARCH_PLAN.html",
                      "selected_secondary_candidate": selected,
                      "dataset_or_model_file_downloads": False, "new_experiments": False}, indent=2))


if __name__ == "__main__":
    main()
