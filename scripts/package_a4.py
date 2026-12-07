"""Package committed A4 deliverables, complete source and genuine Git history."""
import argparse
import hashlib
import io
import json
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import ROOT
from scripts.a4_scope import closed_historical_development, current_scope
from scripts.memory_module_paths import active_memory_module
from scripts.paper_inputs import verify_paper_inputs
from scripts.scan_shared_source import check, local_secrets


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", action="store_true", help="Explicitly package an unfinished registered-development checkpoint")
    args = parser.parse_args()
    if git("status", "--porcelain").strip():
        raise SystemExit("Commit the final source and evidence before creating the archive")
    analysis_source = current_scope()["results"]
    analysis = json.loads((ROOT / analysis_source / "analysis.json").read_text(encoding="utf-8"))
    paper = json.loads((ROOT / "results/a4/paper_build.json").read_text(encoding="utf-8"))
    pitch = json.loads((ROOT / "results/a4/pitch_build.json").read_text(encoding="utf-8"))
    human = json.loads((ROOT / "results/a4_closeout/human_evaluation.json").read_text(encoding="utf-8"))
    memory_source = "results/a4_memory_v4" if (ROOT / "data/memory_development_v4/study.json").exists() else "results/a4_memory_v3"
    memory = json.loads((ROOT / memory_source / "paper_summary.json").read_text(encoding="utf-8"))
    retained_path = ROOT / "results/a4_retained_development/scored.json"
    retained = json.loads(retained_path.read_text(encoding="utf-8")) if retained_path.exists() else {}
    module_path = ROOT / (active_memory_module()["out"]+"/scored.json")
    module = json.loads(module_path.read_text(encoding="utf-8")) if module_path.exists() else {}
    if not args.checkpoint and (ROOT / active_memory_module()["study"]).exists() and module.get("status") != "complete_development_calibration":
        raise SystemExit("The newly registered memory module is unfinished; do not label an older ZIP as including it")
    registered_development_complete = (memory.get("all_currently_accepted_probes_completed") is True
                                      and retained.get("status") == "complete_development_calibration")
    historical_closed = closed_historical_development()
    if not args.checkpoint and not registered_development_complete and not historical_closed:
        raise SystemExit("Registered development runs are unfinished. Use --checkpoint only for an explicitly incomplete archive.")
    if analysis["status"] != "complete_limited_comparison" or paper["preview"] or not pitch["final"]:
        raise SystemExit("Final packaging refused: comparison/paper/pitch is not final")
    for artifact in (paper, pitch):
        if artifact.get("analysis_source", "results/a4") != analysis_source or artifact.get("freeze_sha256", analysis["freeze_sha256"]) != analysis["freeze_sha256"]:
            raise SystemExit("Paper or pitch does not match the active frozen analysis")
    if not paper["within_official_page_range"]:
        raise SystemExit("Paper page range is not met")
    verify_paper_inputs(ROOT, paper)
    visual = json.loads((ROOT / "results/a4/visual_qa.json").read_text(encoding="utf-8"))
    reproduction = json.loads((ROOT / "results/a4/reproduction_check.json").read_text(encoding="utf-8"))
    if not reproduction.get("passed"):
        raise SystemExit("Clean-source rescoring is not verified")
    if analysis_source == "results/a4_expanded" and not reproduction.get("expanded_three_reviewer_analysis_checked"):
        raise SystemExit("Expanded clean-source rescoring is not verified")
    if not args.checkpoint and module:
        from eval.common import read_jsonl
        from eval.memory_module_bounded import STUDY as MODULE_STUDY
        from eval.memory_module_bounded import selected_items as module_items
        from eval.memory_module_bounded import verify as verify_module
        from scripts.analyze_memory_module import analyse as analyse_module
        module_study = verify_module()
        directory = module_path.parent
        actual_module = analyse_module(module_items(), read_jsonl(directory / "observations.jsonl"), module_study,
                                       read_jsonl(directory / "preparations.jsonl"), read_jsonl(directory / "model_calls.jsonl"),
                                       read_jsonl(directory / "responses.jsonl"))
        if module.get("study_sha256") != digest(MODULE_STUDY.read_bytes()) or any(module.get(k) != v for k, v in actual_module.items()):
            raise SystemExit("Memory-module summary differs from its raw shared records")
        if not reproduction.get("bilingual_memory_module_checked"):
            raise SystemExit("The new memory module has not passed clean-source rescoring")
        if r"\input{generated_memory/module_experiment.tex}" not in (ROOT / "submission/a4/paper/main.tex").read_text(encoding="utf-8"):
            raise SystemExit("The paper omits the completed memory module")
    if not args.checkpoint and not historical_closed:
        from eval.common import read_jsonl
        from eval.retained_development import STUDY, selected_items, verify
        from scripts.analyze_retained_development import analyse
        study = verify()
        directory = retained_path.parent
        actual = analyse(selected_items(), read_jsonl(directory / "observations.jsonl"), study,
                         read_jsonl(directory / "preparations.jsonl"), read_jsonl(directory / "model_calls.jsonl"),
                         read_jsonl(directory / "responses.jsonl"))
        if retained.get("study_sha256") != digest(STUDY.read_bytes()) or any(retained.get(key) != value for key, value in actual.items()):
            raise SystemExit("Development summary differs from its shared observations; rescore before packaging")
        if not reproduction.get("accepted_development_compaction_checked"):
            raise SystemExit("Clean-source development rescoring is not verified")
        if r"\input{generated_memory/retained_development.tex}" not in (ROOT / "submission/a4/paper/main.tex").read_text(encoding="utf-8"):
            raise SystemExit("The paper omits the completed registered compaction calibration")
    for document in visual["documents"]:
        if digest((ROOT / document["file"]).read_bytes()) != document["sha256"]:
            raise SystemExit("Visually inspected document changed: " + document["file"])
        if len(document["pages_visually_inspected_by_agent"]) != document["pages"]:
            raise SystemExit("Incomplete visual inspection")
    security = check(history=True)
    if not security["passed"]:
        raise SystemExit("Known project secret detected; no release archive created")
    secrets = local_secrets()
    head = git("rev-parse", "HEAD").decode().strip()
    branch = git("branch", "--show-current").decode().strip()
    remote = git("ls-remote", "--heads", "origin", branch).decode().split()
    remote_head = remote[0] if remote else None
    current_ci_path = ROOT / "dist/assignment4_closeout_ci.json"
    current_ci = json.loads(current_ci_path.read_text(encoding="utf-8")) if current_ci_path.exists() else None
    if not args.checkpoint and (not current_ci or current_ci.get("ci_head_sha") != head
                               or current_ci.get("ci_conclusion") != "success"
                               or current_ci.get("remote_head") != head or remote_head != head):
        raise SystemExit("Final archive needs a successful CI run for its published commit; capture it with scripts.github_a4 --out dist/assignment4_closeout_ci.json")
    previous = ROOT / "dist/Anchor_Assignment3_Submission.zip"
    old_digest = digest(previous.read_bytes()) if previous.exists() else None
    expected_old = "68c6d334c9c190e41b41ab31a07feaa8d44868f64acd171f8efb5ed73d5eda45"
    if old_digest is not None and old_digest != expected_old:
        raise SystemExit("Original Assignment 3 ZIP differs from the preserved baseline; inspect it before packaging")
    source_archive = zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", "HEAD")))
    source = {name: source_archive.read(name) for name in source_archive.namelist() if not name.endswith("/")}
    prohibited = {".env", ".git", "private", "runtime", "models", ".venv", "node_modules", "cloud-review", "tmp", "dist", "output"}
    for name, data in source.items():
        path = Path(name)
        if path.parts[0] in prohibited or path.suffix in {".gguf", ".db", ".log"}:
            raise SystemExit(f"Prohibited release path: {name}")
        if any(secret in data for secret in secrets):
            raise SystemExit(f"Actual local secret in release file: {name}")
    required = ["Anchor_Research_Paper.pdf", pitch.get("file", "Anchor_Investor_Pitch.pptx"), pitch.get("pdf_file", "Anchor_Investor_Pitch.pdf"),
                "AI_CARD.md", "AI_TOOLS_DECLARATION.md", "EVIDENCE_CHECKLIST.md", "OpenAPI.json", "START_HERE.html"]
    for name in required:
        if "submission/a4/"+name not in source:
            raise SystemExit("Missing A4 deliverable: "+name)
    files = {"source/"+name: data for name, data in source.items()}
    if current_ci:
        files["FINAL_CI_VERIFICATION.json"] = (json.dumps(current_ci, indent=2)+"\n").encode()
    for name in required:
        data = source["submission/a4/"+name]
        if name == "START_HERE.html":
            data = data.decode().replace("../../docs/", "source/docs/").replace("../../knowledge/", "source/knowledge/")
            data = data.replace("../../data/", "source/data/").replace("../../results/", "source/results/").encode()
        files[name] = data
    for name, data in source.items():
        if name.startswith("submission/a4/paper/"):
            files["paper/"+name.removeprefix("submission/a4/paper/")] = data
    files["README.txt"] = ("Anchor / AI-4009 Assignment 4 / R&D Product\n\n"
        "Open START_HERE.html. The root contains the paper, editable pitch, AI card and evidence checklist.\n"
        "Complete committed source and the teammate/agent knowledge base are under source/.\n"
        "For model-free rescoring: cd source, install requirements.lock, then python -m scripts.analyze_a4.\n"
        "For Git-backed reproduction: git clone repository.bundle restored-repository\n"
        "Use the documented branch and asset permissions; no weights, private codes, API keys or local databases are included.\n\n"
        "The limited component comparison is complete. The original held-out long-memory study remains unfinished. Actual\n"
        f"two-person judgments on {human['outputs']} actual generated drafts are included in source/results/a4_closeout/. Task completion, rule editing,\n"
        "audit history and file exports are implemented. Live account verification is deferred to the team onsite. See source/docs/A4_SCOPE_AUDIT.md. Genuine contribution/live-evaluation requirements\n"
        "remain human matters; the checklist does not invent their completion.\n\n"
        "The protected public demo link requires the host laptop and connector to stay on. Ask Zaeem\n"
        "privately for its access code; it is not in this archive or GitHub. The review forms are a separate service.\n").encode()
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    bundle = dist / "Anchor_Assignment4_Repository.bundle"
    subprocess.run(["git", "bundle", "create", str(bundle), "--all"], cwd=ROOT, check=True, capture_output=True)
    subprocess.run(["git", "bundle", "verify", str(bundle)], cwd=ROOT, check=True, capture_output=True)
    files["repository.bundle"] = bundle.read_bytes()
    manifest = {"created_at": datetime.now(timezone.utc).isoformat(), "git_head": head, "branch": branch,
                "repository": "https://github.com/zae-em/GENAI_A3", "remote_head": remote_head,
                "packaged_commit_published": remote_head == head, "experiment_status": analysis["status"],
                "final_commit_ci": current_ci,
                "analysis_source": analysis_source, "freeze_sha256": analysis["freeze_sha256"],
                "memory_development": json.loads((ROOT / memory_source / "paper_summary.json").read_text(encoding="utf-8"))
                    if (ROOT / memory_source / "paper_summary.json").exists() else None,
                "observations": analysis["observations"], "expected_observations": analysis["expected_observations"],
                "fully_submission_ready": False, "evidence_checklist": "EVIDENCE_CHECKLIST.md",
                "classification": "checkpoint" if args.checkpoint else "completed_available_evidence_with_disclosed_gaps",
                "registered_development_complete": registered_development_complete,
                "historical_development_closed_by_owner_scope": historical_closed,
                "current_scope_audit": json.loads((ROOT / "results/a4_closeout/final_scope_audit.json").read_text(encoding="utf-8")) if historical_closed else None,
                "accepted_development_compaction": retained,
                "sequential_memory_module": module,
                "secret_audit": security, "old_assignment3_zip_sha256": old_digest,
                "old_assignment3_unchanged": old_digest == expected_old if old_digest else None,
                "course_portal_submission_performed": False,
                "files": [{"path": name, "bytes": len(data), "sha256": digest(data)} for name, data in sorted(files.items())]}
    files["PACKAGE_MANIFEST.json"] = (json.dumps(manifest, indent=2)+"\n").encode()
    archive = dist / "Anchor_Assignment4_Package.zip"
    if archive.exists():
        prior = digest(archive.read_bytes())
        snapshot = dist / ("Anchor_Assignment4_Previous_" + prior[:12] + ".zip")
        if not snapshot.exists():
            snapshot.write_bytes(archive.read_bytes())
        if digest(snapshot.read_bytes()) != prior:
            raise ValueError("Previous Assignment 4 ZIP backup does not match")
    prefix = "Anchor_Assignment4/"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as target:
        for name, data in sorted(files.items()):
            target.writestr(prefix+name, data)
    with zipfile.ZipFile(archive) as release:
        if release.testzip() is not None:
            raise ValueError("ZIP integrity failed")
        for name, data in files.items():
            if digest(release.read(prefix+name)) != digest(data):
                raise ValueError("ZIP entry hash mismatch: "+name)
    if previous.exists() and digest(previous.read_bytes()) != old_digest:
        raise ValueError("Old Assignment 3 ZIP changed unexpectedly")
    verification = {"archive": str(archive), "bytes": archive.stat().st_size, "sha256": digest(archive.read_bytes()),
                    "files": len(files), "git_head": head, "packaged_commit_published": remote_head == head,
                    "zip_crc_and_all_entry_hashes_verified": True, "git_bundle_verified": True,
                    "final_commit_ci_passed": current_ci is not None and current_ci.get("ci_head_sha") == head and current_ci.get("ci_conclusion") == "success",
                    "known_secret_history_scan_passed": security["passed"], "fully_submission_ready": False,
                    "registered_development_complete": registered_development_complete,
                    "historical_development_closed_by_owner_scope": historical_closed,
                    "classification": "checkpoint" if args.checkpoint else "completed_available_evidence_with_disclosed_gaps",
                    "reason": "See the explicit missing-evidence checklist; no approvals or ratings are fabricated"}
    (dist / "Anchor_Assignment4_Package.sha256").write_text(verification["sha256"]+"  "+archive.name+"\n", encoding="ascii")
    (dist / "assignment4_package_verification.json").write_text(json.dumps(verification, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(verification, indent=2))


if __name__ == "__main__":
    main()
