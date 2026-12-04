# -*- coding: utf-8 -*-
"""RaWu Py Pyramid — Independent Read-Only Verifier Template (v1.0.0)

Copy to `<your-project>/scripts/steps/verify_<job>.py`.
Rules:
  - Strictly read-only; never import or share logic with the executor script.
  - Assert real output characteristics (content, size, dimensions, HTTP/DB state), not exit codes.
  - Output `verify/golden/<job>_verify.json` with `"pass": true/false` and exit 0 only when all checks pass.
"""
import argparse
import json
import sys
import time
from pathlib import Path


def utf8_console():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def run_checks(target: str) -> list[dict]:
    p = Path(target)
    exists = p.is_file() and p.stat().st_size > 10
    checks = [{"name": "Output file exists and non-empty", "pass": exists, "detail": str(p)}]
    if exists and p.suffix.lower() == ".json":
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            has_chars = isinstance(data, dict) and data.get("chars", 0) > 0
            checks.append({"name": "Valid JSON with positive content length", "pass": has_chars, "detail": f"chars={data.get('chars')}"})
        except Exception as e:
            checks.append({"name": "Valid JSON parse", "pass": False, "detail": str(e)})
    return checks


def main():
    utf8_console()
    ap = argparse.ArgumentParser(description="RaWu Py Pyramid Independent Verifier")
    ap.add_argument("--job", required=True, help="Job name (writes verify/golden/<job>_verify.json)")
    ap.add_argument("--target", required=True, help="Output artifact path / ID to verify")
    a = ap.parse_args()

    checks = run_checks(a.target)
    all_pass = all(c["pass"] for c in checks)
    for idx, c in enumerate(checks, 1):
        print(f"{'[PASS]' if c['pass'] else '[FAIL]'} [{idx}/{len(checks)}] {c['name']}: {c['detail']}")

    out_path = Path("verify") / "golden" / f"{a.job}_verify.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({
        "job": a.job,
        "target": a.target,
        "pass": all_pass,
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "checks": checks,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    sys.exit(0 if all_pass else 1)


if __name__ == "__main__":
    main()
