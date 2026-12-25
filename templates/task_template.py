# -*- coding: utf-8 -*-
# GENERATED-BY: deepseek
"""【拉烏py驗證金字塔】通用任務腳本範本 v3.2（複製後請改寫 load_sources / process_one）

來源標記說明：本行為雙源檢查依據，代表「執行腳本由哪個模型撰寫」。
檢驗腳本（verify_<job>.py）必須由不同模型產生（建議用 core/gemini_verify_writer.py），
否則 gatekeeper auto-seal 會以「同源」為由拒絕封存。
"""
import argparse
import json
import sys
import time
from pathlib import Path


def resolve_project_root() -> Path:
    here = Path(__file__).resolve()
    if here.parent.name == "steps" and here.parent.parent.name == "scripts":
        return here.parents[2]
    return Path.cwd().resolve()


def utf8_console():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def load_sources(input_path: str | None, auto_pick: bool) -> list[dict]:
    """回傳待處理項目清單。請依專案需求改寫。"""
    if auto_pick:
        # TODO: 第三階段排程自動化——主動從專案來源資料夾篩選尚未處理的合適素材
        return [{"id": "auto_001", "source": "AUTO_SELECTED"}]
    if input_path:
        p = Path(input_path)
        if not p.exists():
            raise SystemExit(f"❌ 找不到輸入來源：{p}")
        if p.is_dir():
            return [{"id": f.stem, "source": str(f)} for f in sorted(p.iterdir()) if f.is_file()]
        return [{"id": p.stem, "source": str(p)}]
    raise SystemExit("❌ 請指定 --input <來源路徑> 或使用 --auto-pick")


def backup_before_apply(out_dir: Path):
    """正式寫入前先做備份（L2/L3 必備）。"""
    # TODO: 依專案改為資料庫備份或檔案備份
    pass


def process_one(item: dict, apply_mode: bool, out_dir: Path) -> dict:
    """dry-run 與 apply 共用同一套處理邏輯，只在最後寫入行判斷 apply_mode！"""
    result = {"id": item["id"], "source": item["source"], "status": "dry_run_ok"}
    # TODO: 在此執行計算、轉換、驗證等共通邏輯

    if apply_mode:
        # TODO: 只在這裡做實際寫入（寫檔案 / 呼叫 API / 寫資料庫）
        out_file = out_dir / f"{item['id']}_output.json"
        out_file.write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding="utf-8")
        result["status"] = "applied"
        result["output"] = str(out_file)
    return result


def main():
    utf8_console()
    ap = argparse.ArgumentParser(description="拉烏金字塔標準任務腳本 v3.1")
    ap.add_argument("--input", default="", help="來源檔案或資料夾路徑")
    ap.add_argument("--auto-pick", action="store_true", help="自動篩選來源（排程用）")
    ap.add_argument("--limit", type=int, default=0, help="只處理前 N 筆（0=全部）")
    mode_grp = ap.add_mutually_exclusive_group()
    mode_grp.add_argument("--dry-run", action="store_true", help="預演模式（預設，不寫入正式成品）")
    mode_grp.add_argument("--apply", action="store_true", help="正式寫入（未加為 dry-run）")
    a = ap.parse_args()

    items = load_sources(a.input or None, a.auto_pick)
    if a.limit > 0:
        items = items[:a.limit]

    project_root = resolve_project_root()
    ts = time.strftime("%Y%m%d_%H%M%S")
    out_dir = project_root / "artifacts" / Path(__file__).stem / ts
    out_dir.mkdir(parents=True, exist_ok=True)

    mode = "APPLY" if a.apply else "DRY-RUN"
    print(f"=== [{Path(__file__).stem}] 模式：{mode}｜待處理：{len(items)} 筆 ===")

    if a.apply:
        backup_before_apply(out_dir)

    results = [process_one(it, a.apply, out_dir) for it in items]
    rep = out_dir / "run_report.json"
    rep.write_text(
        json.dumps({"mode": mode, "count": len(results), "items": results}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"✅ 完成（{mode}）：共 {len(results)} 筆｜報表：{rep}")


if __name__ == "__main__":
    main()
