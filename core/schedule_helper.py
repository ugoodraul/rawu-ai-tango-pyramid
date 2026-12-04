# -*- coding: utf-8 -*-
"""RaWu Py Pyramid — Cross-Platform Schedule Helper (v1.0.0)

Copyright (c) 2026 RaWu (https://ugoodraul.com)
License: MIT

- On Windows: registers/lists/removes scheduled tasks via built-in `schtasks` (default dry-run).
- On macOS/Linux: generates the exact `crontab` line ready for `crontab -e`.
"""
import argparse
import platform
import subprocess
import sys
from pathlib import Path


def utf8_console():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def main():
    utf8_console()
    ap = argparse.ArgumentParser(description="RaWu Py Pyramid Schedule Helper")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_reg = sub.add_parser("register", help="Register a scheduled task (Windows) or print cron entry (Unix)")
    p_reg.add_argument("--task-name", required=True, help="Task name (e.g. Pyramid_MyJob_Daily)")
    p_reg.add_argument("--runner", required=True, help="Path to run_<job>.bat or run_<job>.sh")
    p_reg.add_argument("--schedule", default="DAILY", choices=["DAILY", "HOURLY", "WEEKLY"])
    p_reg.add_argument("--time", default="09:00", help="HH:MM (24-hour)")
    p_reg.add_argument("--args", default="--auto-pick --apply", help="Arguments passed to runner")
    p_reg.add_argument("--apply", action="store_true", help="Actually register on Windows (default dry-run)")

    sub.add_parser("list", help="List Pyramid_ scheduled tasks (Windows)")

    p_rm = sub.add_parser("remove", help="Remove a scheduled task (Windows)")
    p_rm.add_argument("--task-name", required=True)
    p_rm.add_argument("--apply", action="store_true")

    a = ap.parse_args()
    is_win = platform.system() == "Windows"

    if a.cmd == "register":
        runner = Path(a.runner).resolve()
        if not runner.is_file():
            raise SystemExit(f"ERROR: Runner not found: {runner}")

        if not is_win:
            hh, mm = (a.time.split(":") + ["00"])[:2]
            cron_expr = f"{int(mm)} * * * *" if a.schedule == "HOURLY" else f"{int(mm)} {int(hh)} * * *"
            print("# Add the following line via `crontab -e`:")
            print(f'{cron_expr} "{runner}" {a.args}')
            return

        tr = f'cmd /c ""{runner}" {a.args}"'
        cmd = ["schtasks", "/Create", "/F", "/SC", a.schedule, "/ST", a.time, "/TN", a.task_name, "/TR", tr]
        if not a.apply:
            print("[DRY-RUN] Command preview (add --apply to register):")
            print("  ", " ".join(cmd))
            return
        r = subprocess.run(cmd, capture_output=True, text=True)
        print(r.stdout or r.stderr)
        sys.exit(r.returncode)

    elif a.cmd == "list":
        if not is_win:
            print("Run `crontab -l` on macOS/Linux.")
            return
        r = subprocess.run(["schtasks", "/Query", "/FO", "LIST"], capture_output=True, text=True)
        for block in r.stdout.split("\n\n"):
            if "Pyramid_" in block:
                print(block.strip())
                print("-" * 40)

    elif a.cmd == "remove":
        if not is_win:
            print("Edit with `crontab -e` on macOS/Linux.")
            return
        cmd = ["schtasks", "/Delete", "/F", "/TN", a.task_name]
        if not a.apply:
            print("[DRY-RUN] Command preview:", " ".join(cmd))
            return
        r = subprocess.run(cmd, capture_output=True, text=True)
        print(r.stdout or r.stderr)
        sys.exit(r.returncode)


if __name__ == "__main__":
    main()
