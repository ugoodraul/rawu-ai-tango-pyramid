# -*- coding: utf-8 -*-
# GENERATED-BY: deepseek
"""Demo Task Script for RaWu Py Pyramid."""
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


def load_sources(input_path: str | None, auto_pick: bool) -> list[dict]:
    if auto_pick:
        d = Path("data")
        return [{"id": f.stem, "source": str(f)} for f in sorted(d.iterdir()) if f.is_file()] if d.is_dir() else []
    if input_path:
        p = Path(input_path)
        if not p.exists():
            raise SystemExit(f"ERROR: Not found: {p}")
        return [{"id": f.stem, "source": str(f)} for f in sorted(p.iterdir()) if f.is_file()] if p.is_dir() else [{"id": p.stem, "source": str(p)}]
    raise SystemExit("ERROR: Provide --input <path> or --auto-pick.")


def main():
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="")
    ap.add_argument("--auto-pick", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    items = load_sources(a.input or None, a.auto_pick)
    if a.limit > 0:
        items = items[:a.limit]

    out_dir = Path("artifacts") / "demo_process" / time.strftime("%Y%m%d_%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for it in items:
        txt = Path(it["source"]).read_text(encoding="utf-8", errors="replace")
        row = {"id": it["id"], "chars": len(txt), "lines": len(txt.splitlines()), "status": "dry_run_ok"}
        if a.apply:
            fp = out_dir / f"{it['id']}_output.json"
            fp.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")
            row["status"] = "applied"
            row["output"] = str(fp)
        results.append(row)

    print(json.dumps({"mode": "APPLY" if a.apply else "DRY-RUN", "items": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
