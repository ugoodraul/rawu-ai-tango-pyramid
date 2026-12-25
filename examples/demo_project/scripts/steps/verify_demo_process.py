# -*- coding: utf-8 -*-
# GENERATED-BY: gemini-api
"""Independent Read-Only Verifier for Demo Task."""
import argparse
import json
import sys
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--target", required=True)
    a = ap.parse_args()

    p = Path(a.target)
    exists = p.is_file() and p.stat().st_size > 10
    checks = [{"name": "Output exists & non-empty", "pass": exists, "detail": str(p)}]
    if exists:
        data = json.loads(p.read_text(encoding="utf-8"))
        checks.append({"name": "Positive char count", "pass": data.get("chars", 0) > 0, "detail": str(data.get("chars"))})

    ok = all(c["pass"] for c in checks)
    out = Path("verify") / "golden" / f"{a.job}_verify.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"job": a.job, "pass": ok, "time": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": checks}, ensure_ascii=False, indent=2), encoding="utf-8")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
