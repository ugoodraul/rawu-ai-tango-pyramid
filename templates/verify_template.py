# -*- coding: utf-8 -*-
# GENERATED-BY: gemini-api
"""【拉烏py驗證金字塔】獨立唯讀檢驗腳本範本 verify_template.py（v3.2）

使用方式：由獨立代理複製到 <專案>\\scripts\\steps\\verify_<job>.py 並實作 run_checks()。
建議直接由 core/gemini_verify_writer.py 產生，確保「檢驗者 ≠ 撰寫者」。
規則：
  1. 嚴格唯讀，絕不修改任何資料或呼叫主腳本程式碼。
  2. 檢查真實產物內容特徵（不可只看檔案存在或 HTTP 200）。
  3. 結果寫入 <專案>\\verify\\golden\\<job>_verify.json（必含 "job"、"pass": true/false 與非空 "checks"），全過才 exit 0。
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


def run_checks(target: str) -> list[dict]:
    """回傳 [{"name": str, "pass": bool, "detail": str}]。請依專案改寫真實檢查。"""
    p = Path(target)
    checks = []
    checks.append({"name": "產物檔案存在且非空", "pass": p.is_file() and p.stat().st_size > 10, "detail": str(p)})
    # TODO: 加上內容特徵、尺寸、MD5、外部 API／DB 交叉比對
    return checks


def main():
    utf8_console()
    ap = argparse.ArgumentParser(description="拉烏金字塔獨立唯讀檢驗腳本 v3.1")
    ap.add_argument("--job", required=True, help="對應任務名稱（決定輸出 verify/golden/<job>_verify.json）")
    ap.add_argument("--target", required=True, help="要檢驗的真實產物路徑／ID／slug")
    a = ap.parse_args()

    checks = run_checks(a.target)
    all_pass = bool(checks) and all(bool(c.get("pass")) for c in checks)
    for idx, c in enumerate(checks, 1):
        print(f"{'✅' if c['pass'] else '❌'} [{idx}/{len(checks)}] {c['name']}：{c['detail']}")

    project_root = resolve_project_root()
    out_path = project_root / "verify" / "golden" / f"{a.job}_verify.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(
            {
                "job": a.job,
                "target": a.target,
                "pass": all_pass,
                "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                "checks": checks,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"\n結果：{'✅ PASS' if all_pass else '❌ FAIL'} → {out_path}")
    sys.exit(0 if all_pass else 1)


if __name__ == "__main__":
    main()
