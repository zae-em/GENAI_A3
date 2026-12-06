"""Finish accepted local development checks after an existing driver exits.

Windows only. Keeps the system awake while working, restores the thread's power
request on exit, never downloads assets, and never starts a held-out study.
"""
import argparse
import ctypes
import json
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from ctypes import wintypes
from datetime import datetime, timezone

from app.core.config import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--after-pid", required=True, type=int)
    args = parser.parse_args()
    if sys.platform != "win32":
        raise SystemExit("This power-aware local queue is only for Windows")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.SetThreadExecutionState.argtypes = [wintypes.DWORD]
    kernel.SetThreadExecutionState.restype = wintypes.DWORD
    runtime = ROOT / "runtime"
    runtime.mkdir(exist_ok=True)
    handle = kernel.OpenProcess(0x100000, False, args.after_pid)
    if not handle:
        raise OSError(ctypes.get_last_error(), "The existing driver could not be bound safely")
    status = runtime / "local-development-queue.json"

    def record(stage, **extra):
        value = {"updated_at": datetime.now(timezone.utc).isoformat(), "stage": stage,
                 "after_pid": args.after_pid, "held_out_study_started": False, "downloads": False, **extra}
        status.write_text(json.dumps(value, indent=2)+"\n", encoding="utf-8")
        print(json.dumps(value), flush=True)

    try:
        with closing(sqlite3.connect(runtime / "local-development-queue.lock.db", timeout=0)) as lock:
            lock.execute("BEGIN EXCLUSIVE")
            if not kernel.SetThreadExecutionState(0x80000001):
                raise OSError("Could not request awake time for the local evaluation")
            record("waiting_for_current_driver")
            while True:
                state = kernel.WaitForSingleObject(handle, 0)
                if state == 0:
                    break
                if state != 258:
                    raise OSError("The original driver's process state could not be verified")
                time.sleep(10)
            # The original driver loaded its Qwen item list before the last
            # acceptances arrived. Resume both candidates; completed rows are
            # checked and skipped by the unchanged registered runner.
            for model in ("qwen", "alif"):
                record("resuming_accepted_development", model=model)
                subprocess.run([sys.executable, "-X", "utf8", "-m", "eval.timed_development_cached",
                                "run", "--model", model], cwd=ROOT, check=True)
            record("reporting_complete_development")
            subprocess.run([sys.executable, "-m", "scripts.report_timed_development",
                            "--require-available-complete"], cwd=ROOT, check=True)
            subprocess.run([sys.executable, "-m", "scripts.update_knowledge"], cwd=ROOT, check=True)
            record("development_complete_not_full_project_complete")
    except Exception as exc:
        record("stopped_with_error", error=type(exc).__name__)
        raise
    finally:
        kernel.SetThreadExecutionState(0x80000000)
        kernel.CloseHandle(handle)


if __name__ == "__main__":
    main()
