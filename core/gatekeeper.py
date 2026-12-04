# -*- coding: utf-8 -*-
"""RaWu Py Pyramid — Cross-Platform Gatekeeper Engine (v1.0.0)

Copyright (c) 2026 RaWu (https://ugoodraul.com)
License: MIT
Dependencies: Python 3.10+ standard library only (zero third-party packages).

Features:
  1. Heuristic + AST static classifier (auto-detects L1 / L2 / L3, ignoring comment noise).
  2. Three-piece SHA-256 ledger lock (script + config + sample/extra files) in `verify/ledger.json`.
  3. Cross-platform runner generation:
       - Windows: `run_<job>.bat` (double-click opens Tkinter GUI; with args runs CLI/scheduler)
       - macOS/Linux: `run_<job>.sh` (executable shell runner with automatic gate check)
  4. Auditable emergency bypass log (`verify/bypass_log.jsonl`).
"""
import argparse
import ast
import datetime as dt
import hashlib
import json
import os
import platform
import re
import stat
import sys
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parent
UI_LAUNCHER = CORE_DIR / "ui_launcher.py"

# Dangerous AST call targets that always force L3 (hard to bypass, ignores comments)
L3_CALL_NAMES = {
    "rmtree", "unlink", "remove", "removedirs", "rmdir",
    "chmod", "chown", "system",
}
L3_KEYWORD_RE = re.compile(
    r"\b(payuni|stripe|paypal|payment|invoice|dns|certbot|sshd|wp-config|nginx|drop\s+table|truncate\s+table|delete\s+from|alter\s+user)\b|(金流|支付|電子發票|帳密|權限|301)",
    re.IGNORECASE,
)
L2_KEYWORD_RE = re.compile(
    r"(--apply|mysqldump|put_object|delete_object|open_sftp|media\s+import|requests\.(post|put|patch|delete)|write_bytes|write_text|UPDATE\s+|INSERT\s+INTO)",
    re.IGNORECASE,
)


def utf8_console():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def _extract_code_signals(source: str) -> tuple[set[str], list[str]]:
    """Use Python AST to extract real function call names & string literals (ignoring comments)."""
    calls: set[str] = set()
    strings: list[str] = []
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return calls, [source]

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                calls.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                calls.add(node.func.attr)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            strings.append(node.value)
        elif isinstance(node, ast.Name):
            strings.append(node.id)
    return calls, strings


def auto_classify(project: Path, script_path: Path, extra_text: str = "") -> tuple[str, list[str]]:
    """Heuristic + AST static risk classifier (L1 / L2 / L3).

    Note: Static analysis is a safety net, not a formal proof. Users may always escalate
    a job manually with `--min-level L2` or `--min-level L3` (monotonic: can escalate, never downgrade).
    """
    p = script_path if script_path.is_absolute() else (project / script_path).resolve()
    content = p.read_text(encoding="utf-8", errors="ignore") if p.is_file() else ""

    calls, tokens = _extract_code_signals(content)
    code_text = f"{p.name}\n{extra_text}\n" + "\n".join(tokens)

    l3_reasons: list[str] = []
    bad_calls = sorted(calls & L3_CALL_NAMES)
    if bad_calls:
        l3_reasons.append(f"AST destructive/system call: {', '.join(bad_calls)}")
    kw3 = sorted({m.group(0) for m in L3_KEYWORD_RE.finditer(code_text)})
    if kw3:
        l3_reasons.append(f"High-risk domain keyword: {', '.join(kw3[:6])}")
    if l3_reasons:
        return "L3", l3_reasons

    kw2 = sorted({m.group(0) for m in L2_KEYWORD_RE.finditer(code_text)})
    if kw2:
        return "L2", [f"Write/batch operation detected: {', '.join(kw2[:6])}"]

    return "L1", ["Read-only / lightweight script (no write or high-risk signals detected)"]


def max_level(a: str, b: str) -> str:
    rank = {"L1": 1, "L2": 2, "L3": 3}
    a, b = a.upper(), b.upper()
    return a if rank.get(a, 1) >= rank.get(b, 1) else b


def compute_bundle_hash(project: Path, files: list[str]) -> tuple[str, dict[str, str]]:
    if not files:
        raise SystemExit("ERROR: --files requires at least one file.")
    per_file: dict[str, str] = {}
    h_all = hashlib.sha256()
    proj_res = project.resolve()
    for raw in sorted(files):
        p = Path(raw)
        if not p.is_absolute():
            p = (proj_res / p).resolve()
        if not p.is_file():
            raise SystemExit(f"ERROR: Locked file not found: {p}")
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        try:
            rel = p.relative_to(proj_res).as_posix()
        except ValueError:
            rel = p.as_posix()
        per_file[rel] = digest
        h_all.update(f"{rel}:{digest}\n".encode("utf-8"))
    return h_all.hexdigest(), per_file


def ledger_path(project: Path) -> Path:
    return project / "verify" / "ledger.json"


def load_ledger(project: Path) -> dict:
    p = ledger_path(project)
    if not p.exists():
        return {"version": "1.0.0", "entries": {}}
    return json.loads(p.read_text(encoding="utf-8"))


def save_ledger(project: Path, data: dict):
    p = ledger_path(project)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def generate_runners(
    project: Path, job: str, level: str, script_rel: str, lock_files: list[str], default_args: str
) -> list[Path]:
    """Generate cross-platform runners (`run_<job>.bat` on Windows + `run_<job>.sh` on Unix)."""
    meta_path = project / "verify" / f"{job}_runner.json"
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta = {
        "job": job,
        "level": level,
        "project": str(project),
        "script": script_rel,
        "lock_files": lock_files,
        "default_args": default_args,
    }
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    gk = str(Path(__file__).resolve())
    ui = str(UI_LAUNCHER.resolve())
    files_arg = " ".join(f'"{f}"' for f in lock_files)
    created: list[Path] = []

    # 1. Windows .bat (double-click -> Tkinter UI; with args -> CLI / Task Scheduler)
    bat_path = project / f"run_{job}.bat"
    bat = f"""@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "{project}"

if "%~1"=="" (
    python "{ui}" --meta "{meta_path}"
    exit /b %ERRORLEVEL%
)

echo === [1/2] RaWu Py Pyramid Gatekeeper Check ({level}) ===
python "{gk}" check --project "{project}" --name "{job}" --level {level} --files {files_arg}
if %ERRORLEVEL% NEQ 0 (
    echo [BLOCKED] Gatekeeper check failed. Execution aborted.
    exit /b 1
)

echo === [2/2] Gate passed. Running {script_rel} ===
python "{script_rel}" %*
exit /b %ERRORLEVEL%
"""
    bat_path.write_bytes(bat.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
    created.append(bat_path)

    # 2. macOS / Linux .sh (CLI / cron)
    sh_path = project / f"run_{job}.sh"
    sh = f"""#!/usr/bin/env bash
set -euo pipefail
export PYTHONUTF8=1
cd "{project.as_posix()}"

if [ $# -eq 0 ]; then
  python3 "{Path(ui).as_posix()}" --meta "{meta_path.as_posix()}"
  exit $?
fi

echo "=== [1/2] RaWu Py Pyramid Gatekeeper Check ({level}) ==="
python3 "{Path(gk).as_posix()}" check --project "{project.as_posix()}" --name "{job}" --level {level} --files {files_arg}

echo "=== [2/2] Gate passed. Running {script_rel} ==="
python3 "{script_rel}" "$@"
"""
    sh_path.write_bytes(sh.replace("\r\n", "\n").encode("utf-8"))
    if platform.system() != "Windows":
        sh_path.chmod(sh_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    created.append(sh_path)
    return created


def cmd_classify(a):
    project = Path(a.project).resolve()
    lvl, reasons = auto_classify(project, Path(a.script), a.action_text)
    if a.min_level:
        lvl = max_level(lvl, a.min_level)
    print(json.dumps({"script": a.script, "level": lvl, "reasons": reasons}, ensure_ascii=False, indent=2))


def cmd_auto_seal(a):
    project = Path(a.project).resolve()
    script_p = Path(a.script)
    abs_script = script_p if script_p.is_absolute() else (project / script_p).resolve()
    if not abs_script.is_file():
        raise SystemExit(f"ERROR: Script not found: {abs_script}")

    job = a.name or abs_script.stem
    try:
        script_rel = abs_script.relative_to(project).as_posix()
    except ValueError:
        script_rel = abs_script.as_posix()

    lvl, reasons = auto_classify(project, abs_script, a.action_text)
    if a.min_level:
        lvl = max_level(lvl, a.min_level)
    print(f"[CLASSIFY] {job} -> {lvl} ({'; '.join(reasons)})")

    lock_files = [script_rel] + list(a.extra_files or [])

    if lvl == "L1":
        runners = generate_runners(project, job, "L1", script_rel, lock_files, a.apply_args)
        print(f"[OK] L1 lightweight job — generated runners: {', '.join(r.name for r in runners)}")
        return

    rep = Path(a.verify_report) if a.verify_report else (project / "verify" / "golden" / f"{job}_verify.json")
    if not rep.is_absolute():
        rep = (project / rep).resolve()
    if not rep.is_file():
        raise SystemExit(
            f"[BLOCKED] Missing golden verification receipt: {rep}\n"
            f"Run Before-Fail -> Apply -> After-Pass on edge-case samples first."
        )
    rj = json.loads(rep.read_text(encoding="utf-8"))
    if isinstance(rj, dict) and "pass" in rj and not rj["pass"]:
        raise SystemExit(f"[BLOCKED] Verification receipt {rep.name} is FAIL. Cannot seal.")

    review_ev = ""
    if lvl == "L3":
        if a.review_evidence:
            evp = Path(a.review_evidence)
            evp = evp if evp.is_absolute() else (project / evp).resolve()
        else:
            rdir = project / "verify" / "review"
            matches = sorted(rdir.glob(f"{job}_review.*")) if rdir.exists() else []
            evp = matches[-1] if matches else (rdir / f"{job}_review.md")
        if not evp.is_file():
            raise SystemExit(
                f"[BLOCKED] L3 requires independent review/sandbox evidence: {evp}\n"
                f"Place cross-model review, sandbox log, or screenshot at verify/review/{job}_review.*"
            )
        review_ev = str(evp)

    bundle_hash, per_file = compute_bundle_hash(project, lock_files)
    now = dt.datetime.now()
    exp = now + dt.timedelta(days=a.expires_days)
    data = load_ledger(project)
    data["entries"][job] = {
        "level": lvl,
        "reasons": reasons,
        "bundle_hash": bundle_hash,
        "files": per_file,
        "verify_report": str(rep),
        "review_evidence": review_ev,
        "sealed_at": now.isoformat(timespec="seconds"),
        "expires_at": exp.isoformat(timespec="seconds"),
    }
    save_ledger(project, data)

    runners = generate_runners(project, job, lvl, script_rel, lock_files, a.apply_args)
    print(f"[SEALED] {job} ({lvl}) | SHA-256: {bundle_hash[:16]}... | Expires: {exp.strftime('%Y-%m-%d')}")
    print(f"[RUNNERS] {', '.join(str(r) for r in runners)}")


def cmd_check(a):
    project = Path(a.project).resolve()
    lvl = a.level.upper()
    for f in a.files:
        auto_lvl, reasons = auto_classify(project, Path(f), a.action_text)
        if max_level(lvl, auto_lvl) != lvl:
            lvl = max_level(lvl, auto_lvl)
            print(f"[ESCALATED] Auto-upgraded to {lvl}: {'; '.join(reasons)}")

    if lvl == "L1":
        print(f"[PASS] {a.name} (L1) — no automated gate required.")
        return

    data = load_ledger(project)
    entry = data.get("entries", {}).get(a.name)
    if not entry:
        raise SystemExit(f"[BLOCKED] {a.name} has no sealed ledger entry. Run auto-seal first.")

    if max_level(entry.get("level", "L1"), lvl) != entry.get("level", "L1"):
        raise SystemExit(f"[BLOCKED] {a.name} requires {lvl}, but ledger only sealed {entry.get('level')}.")

    cur_hash, _ = compute_bundle_hash(project, a.files)
    if cur_hash != entry.get("bundle_hash"):
        raise SystemExit(
            f"[BLOCKED] {a.name} bundle SHA-256 mismatch (file modified after sealing)!\n"
            f"  Sealed : {entry.get('bundle_hash', '')[:16]}...\n"
            f"  Current: {cur_hash[:16]}..."
        )

    exp = dt.datetime.fromisoformat(entry["expires_at"])
    if dt.datetime.now() > exp:
        raise SystemExit(f"[BLOCKED] {a.name} ledger expired on {entry['expires_at']}. Re-verify samples.")

    if lvl == "L3":
        ev = entry.get("review_evidence", "")
        if not ev or not Path(ev).exists():
            raise SystemExit(f"[BLOCKED] {a.name} missing L3 review evidence: {ev}")

    print(f"[PASS] {a.name} ({lvl}) — bundle hash verified (valid until {entry['expires_at']}).")


def cmd_bypass(a):
    if not a.reason or len(a.reason.strip()) < 4:
        raise SystemExit("ERROR: --reason must be at least 4 characters.")
    project = Path(a.project).resolve()
    p = project / "verify" / "bypass_log.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {
        "time": dt.datetime.now().isoformat(timespec="seconds"),
        "name": a.name,
        "user": os.environ.get("USERNAME") or os.environ.get("USER") or "unknown",
        "reason": a.reason.strip(),
    }
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"[BYPASS LOGGED] {p}")


def main():
    utf8_console()
    ap = argparse.ArgumentParser(description="RaWu Py Pyramid — Gatekeeper Engine v1.0")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_cl = sub.add_parser("classify", help="Auto-classify script risk level (L1/L2/L3)")
    p_cl.add_argument("--project", default=".")
    p_cl.add_argument("--script", required=True)
    p_cl.add_argument("--min-level", default="", choices=["", "L1", "L2", "L3"])
    p_cl.add_argument("--action-text", default="")
    p_cl.set_defaults(func=cmd_classify)

    p_as = sub.add_parser("auto-seal", help="Classify, verify receipts, seal SHA-256 ledger & generate runners")
    p_as.add_argument("--project", default=".")
    p_as.add_argument("--script", required=True)
    p_as.add_argument("--name", default="")
    p_as.add_argument("--min-level", default="", choices=["", "L1", "L2", "L3"])
    p_as.add_argument("--extra-files", nargs="*", default=[])
    p_as.add_argument("--verify-report", default="")
    p_as.add_argument("--review-evidence", default="")
    p_as.add_argument("--apply-args", default="--apply")
    p_as.add_argument("--action-text", default="")
    p_as.add_argument("--expires-days", type=int, default=30)
    p_as.set_defaults(func=cmd_auto_seal)

    p_chk = sub.add_parser("check", help="Enforce ledger & hash gate before execution")
    p_chk.add_argument("--project", default=".")
    p_chk.add_argument("--name", required=True)
    p_chk.add_argument("--level", default="L2")
    p_chk.add_argument("--files", nargs="+", required=True)
    p_chk.add_argument("--action-text", default="")
    p_chk.set_defaults(func=cmd_check)

    p_bp = sub.add_parser("bypass", help="Record an auditable emergency bypass")
    p_bp.add_argument("--project", default=".")
    p_bp.add_argument("--name", required=True)
    p_bp.add_argument("--reason", required=True)
    p_bp.set_defaults(func=cmd_bypass)

    a = ap.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
