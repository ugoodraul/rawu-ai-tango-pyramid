# -*- coding: utf-8 -*-
"""RaWu Py Pyramid — Reusable Task Script Template (v1.0.0)

Copy to `<your-project>/scripts/steps/<job>.py` and customize `load_sources()` and `process_one()`.
Design rules:
  - Single code path shared by `--dry-run` (default) and `--apply` (switch only at final write).
  - Supports `--input <path>` (manual/GUI), `--auto-pick` (scheduled automation), and `--limit N` (sample/canary).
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


def load_sources(input_path: str | None, auto_pick: bool) -> list[dict]:
    if auto_pick:
        data_dir = Path("data")
        if data_dir.is_dir():
            return [{"id": f.stem, "source": str(f)} for f in sorted(data_dir.iterdir()) if f.is_file()]
        return []
    if input_path:
        p = Path(input_path)
        if not p.exists():
            raise SystemExit(f"ERROR: Input path not found: {p}")
        if p.is_dir():
            return [{"id": f.stem, "source": str(f)} for f in sorted(p.iterdir()) if f.is_file()]
        return [{"id": p.stem, "source": str(p)}]
    raise SystemExit("ERROR: Provide --input <path> or --auto-pick.")


def backup_before_apply(out_dir: Path):
    """Implement backup logic (DB dump / file snapshot) before any real write."""
    pass


def process_one(item: dict, apply_mode: bool, out_dir: Path) -> dict:
    src = Path(item["source"])
    content = src.read_text(encoding="utf-8", errors="replace") if src.is_file() else ""
    payload = {"id": item["id"], "source": item["source"], "chars": len(content), "preview": content[:120]}
    result = {**payload, "status": "dry_run_ok"}

    if apply_mode:
        out_file = out_dir / f"{item['id']}_output.json"
        out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        result["status"] = "applied"
        result["output"] = str(out_file)
    return result


def main():
    utf8_console()
    ap = argparse.ArgumentParser(description="RaWu Py Pyramid Task Script")
    ap.add_argument("--input", default="", help="Input file or directory")
    ap.add_argument("--auto-pick", action="store_true", help="Auto-select unprocessed inputs")
    ap.add_argument("--limit", type=int, default=0, help="Process only first N items (0 = all)")
    ap.add_argument("--apply", action="store_true", help="Perform real writes (default: dry-run)")
    a = ap.parse_args()

    items = load_sources(a.input or None, a.auto_pick)
    if a.limit > 0:
        items = items[:a.limit]

    ts = time.strftime("%Y%m%d_%H%M%S")
    out_dir = Path("artifacts") / Path(__file__).stem / ts
    out_dir.mkdir(parents=True, exist_ok=True)

    mode = "APPLY" if a.apply else "DRY-RUN"
    print(f"=== [{Path(__file__).stem}] Mode: {mode} | Items: {len(items)} ===")

    if a.apply:
        backup_before_apply(out_dir)

    results = [process_one(it, a.apply, out_dir) for it in items]
    rep = out_dir / "run_report.json"
    rep.write_text(json.dumps({"mode": mode, "count": len(results), "items": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] {mode}: {len(results)} item(s) -> {rep}")


if __name__ == "__main__":
    main()
