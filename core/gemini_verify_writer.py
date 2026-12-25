# -*- coding: utf-8 -*-
"""【拉烏py驗證金字塔】Gemini 獨立檢驗腳本產生器 gemini_verify_writer.py（v1.0）

職責：只做一件事——叫 Gemini API 寫出 `scripts/steps/verify_<job>.py`。
　執行腳本由 DeepSeek Flash 寫，檢驗腳本由 Gemini 寫，達到「不同模型獨立審查」。

設計紅線：
  1. 本程式**不判斷內容對錯**，只負責產生、靜態檢查、寫檔、留稽核。
  2. 產出的檢驗腳本一律加上 `# GENERATED-BY: gemini-api`，
     供 gatekeeper 的雙源檢查辨識（同源就 FAIL）。
  3. 金鑰只從環境變數 GEMINI_API_KEY 或 --key-file 讀，不寫入任何檔案。
  4. 已有 verify 檔時預設拒寫，需 --overwrite 才覆寫（並自動備份 .bak）。

用法：
  # 產生（預設不覆寫既有檔）
  python gemini_verify_writer.py new --job <job> --task-spec <spec.json> --out <專案>/scripts/steps

  # 內建自測：用假樣本跑一次完整產生流程
  python gemini_verify_writer.py selftest --out <暫存目錄>
"""
import argparse
import datetime as _dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_MODEL = "gemini-3.5-flash"
DEFAULT_KEY_FILE = Path(r"<SECRETS_DIR>/gemini_reviewer_key.txt")
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

# 思考型模型必須給足額度，否則正文會被 thoughtsTokenCount 吃光（實測 100 → MAX_TOKENS 空回應）
MIN_OUTPUT_TOKENS = 8192

SOURCE_MARK = "# GENERATED-BY: gemini-api"
MAX_ATTEMPTS = 3

PROMPT_TEMPLATE = """你是「拉烏py驗證金字塔」的獨立檢驗者。你的唯一工作是寫一支唯讀的 Python 檢驗腳本。

## 任務定義
{task_spec}

## 你要驗證的產物
{target}

## 硬性要求
1. 只用 Python 標準函式庫，不得安裝任何套件。
2. 嚴格唯讀：不得建立、修改、刪除任何檔案，不得呼叫被檢驗的腳本。
3. 必驗「內容」不只是「存在」：檔案存在、可解析、欄位型別正確、數值/特徵符合任務定義。
4. 不得用 exit code 或檔案存在當唯一通過條件。
5. 用 argparse 接收 --job 與 --target 兩個參數，不得寫死路徑。
6. 結果寫入 JSON 檔：<專案根>/verify/golden/<job>_verify.json，內容必須是
   {{"job": <job>, "pass": true/false, "checks": [{{"name": str, "pass": bool, "detail": str}}]}}
   checks 不得為空。
7. 全部檢查通過才 exit 0，否則 exit 1。
8. 第一行必須是：{source_mark}

## 輸出格式
只輸出一個 ```python 程式碼區塊，不要任何說明文字。
"""


# ---------------------------------------------------------------- 金鑰
def resolve_key(key_file: str | None) -> str:
    """優先環境變數，其次 --key-file，最後預設路徑。金鑰不落任何輸出。"""
    env_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if env_key:
        return env_key
    cand = Path(key_file) if key_file else DEFAULT_KEY_FILE
    if cand.is_file():
        k = cand.read_text(encoding="utf-8").strip()
        if k:
            return k
    raise SystemExit(
        "❌ 找不到 Gemini 金鑰。請設環境變數 GEMINI_API_KEY，"
        f"或以 --key-file 指定（預設嘗試：{DEFAULT_KEY_FILE}）"
    )


# ---------------------------------------------------------------- API
def call_gemini(prompt: str, key: str, model: str, timeout: int = 240) -> str:
    """單次呼叫，回傳模型輸出的純文字。任何非 200 或空內容都 raise。"""
    url = ENDPOINT.format(model=model, key=key)
    body = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": MIN_OUTPUT_TOKENS},
        }
    ).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})

    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:600]
        raise RuntimeError(f"HTTP {e.code}：{detail}")
    except Exception as e:
        raise RuntimeError(f"{type(e).__name__}：{e}")

    data = json.loads(raw)
    if "error" in data:
        raise RuntimeError("API 錯誤：" + json.dumps(data["error"], ensure_ascii=False)[:600])

    cands = data.get("candidates") or []
    if not cands:
        raise RuntimeError(f"無 candidates：{raw[:400]}")
    c0 = cands[0]
    parts = (c0.get("content") or {}).get("parts") or []
    if not parts:
        raise RuntimeError(f"無 parts（finishReason={c0.get('finishReason')}）：{raw[:400]}")

    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise RuntimeError("模型回傳空文字")
    return text


# ---------------------------------------------------------------- 解析
def extract_code(text: str) -> str:
    """從模型輸出抽出 python 程式碼區塊。"""
    m = re.search(r"```(?:python|py)?\s*\n(.*?)```", text, re.S)
    code = m.group(1) if m else text
    return code.strip("\n")


def enforce_source_mark(code: str) -> str:
    """確保第一行帶來源標記，供 gatekeeper 雙源檢查。"""
    lines = code.splitlines()
    if lines and lines[0].strip() == SOURCE_MARK:
        return code
    # 移除既有的舊標記行，再統一補在最前面
    lines = [ln for ln in lines if not ln.strip().startswith("# GENERATED-BY:")]
    return SOURCE_MARK + "\n" + "\n".join(lines)


def static_check(code: str) -> tuple[bool, str]:
    """靜態檢查：可編譯、有 argparse、有 --job/--target、有 pass 欄位、不寫死路徑。"""
    try:
        tree = compile(code, "<gemini-output>", "exec")
    except SyntaxError as e:
        return False, f"語法錯誤：第 {e.lineno} 行 {e.msg}"

    problems = []
    if "argparse" not in code:
        problems.append("缺少 argparse")
    if "--job" not in code:
        problems.append("缺少 --job 參數")
    if "--target" not in code:
        problems.append("缺少 --target 參數")
    if '"pass"' not in code and "'pass'" not in code:
        problems.append("缺少 pass 欄位輸出")
    if "checks" not in code:
        problems.append("缺少 checks 清單")
    # 寫死專案絕對路徑（除了註解/文件字串外）→ 提示但不硬擋
    if re.search(r'TARGET\s*=\s*["\'](?:[A-Za-z]:/|[A-Za-z]:\\\\)', code):
        problems.append("疑似寫死 Windows 絕對路徑")

    if problems:
        return False, "；".join(problems)
    return True, "OK"


# ---------------------------------------------------------------- 主流程
def write_verify_script(
    job: str,
    task_spec: str,
    target: str,
    out_dir: Path,
    key: str,
    model: str = DEFAULT_MODEL,
    overwrite: bool = False,
) -> Path:
    """叫 Gemini 寫 verify_<job>.py 並落地。失敗重試至 MAX_ATTEMPTS。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"verify_{job}.py"

    if dest.exists() and not overwrite:
        raise SystemExit(f"⛔ 已存在 {dest}，如需覆寫請加 --overwrite（會先備份 .bak）")

    prompt = PROMPT_TEMPLATE.format(
        task_spec=task_spec.strip(),
        target=target.strip(),
        source_mark=SOURCE_MARK,
    )

    last_err = ""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"[{attempt}/{MAX_ATTEMPTS}] 呼叫 Gemini（{model}）產生 verify_{job}.py ...")
        try:
            raw = call_gemini(prompt, key, model)
        except RuntimeError as e:
            last_err = str(e)
            print(f"    → 呼叫失敗：{last_err}")
            time.sleep(2 * attempt)
            continue

        code = enforce_source_mark(extract_code(raw))
        ok, msg = static_check(code)
        if ok:
            if dest.exists():
                bak = dest.with_suffix(dest.suffix + ".bak")
                bak.write_bytes(dest.read_bytes())
                print(f"    → 已備份舊檔：{bak}")
            dest.write_text(code, encoding="utf-8")
            print(f"    → ✅ 已寫入 {dest}（{len(code.encode('utf-8'))} bytes）")
            return dest
        last_err = msg
        print(f"    → 靜態檢查未過：{msg}")

    raise SystemExit(f"⛔ Gemini 連續 {MAX_ATTEMPTS} 次未產出合格腳本，最後原因：{last_err}")


def write_audit(dest: Path, job: str, model: str, task_spec: str) -> Path:
    """在腳本旁留下稽核檔（stage/model/輸入 sha256），供事後追溯。"""
    import hashlib

    audit = {
        "stage": "gemini_verify_writer",
        "job": job,
        "model": model,
        "source_mark": SOURCE_MARK,
        "script": dest.name,
        "script_sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
        "task_spec_sha256": hashlib.sha256(task_spec.encode("utf-8")).hexdigest(),
        "created_at": _dt.datetime.now().isoformat(timespec="seconds"),
    }
    p = dest.with_name(dest.stem + ".audit.json")
    p.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"    → 稽核檔：{p}")
    return p


def cmd_new(a: argparse.Namespace) -> int:
    key = resolve_key(a.key_file)
    spec_text = Path(a.task_spec).read_text(encoding="utf-8") if a.task_spec else a.task_text
    if not spec_text.strip():
        raise SystemExit("❌ 必須提供任務定義：--task-spec <檔案> 或 --task-text <文字>")

    dest = write_verify_script(
        job=a.job,
        task_spec=spec_text,
        target=a.target,
        out_dir=Path(a.out),
        key=key,
        model=a.model,
        overwrite=a.overwrite,
    )
    write_audit(dest, a.job, a.model, spec_text)
    print(f"\n✅ 完成：{dest}")
    return 0


SELFTEST_SPEC = """計算 add(a, b) 後把結果寫進 output.json，格式為 {"result": int}。
本次要驗的是 a=17, b=25，所以正確結果為 42。"""

SELFTEST_TARGET = '檔案 <專案根>/artifacts/output.json，內容應為 {"result": 42}'


def cmd_selftest(a: argparse.Namespace) -> int:
    """用假樣本驗證本產生器本身可運作（走真實 API）。"""
    key = resolve_key(a.key_file)
    out = Path(a.out)
    dest = write_verify_script(
        job="selftest_add",
        task_spec=SELFTEST_SPEC,
        target=SELFTEST_TARGET,
        out_dir=out,
        key=key,
        overwrite=True,
    )
    write_audit(dest, "selftest_add", a.model, SELFTEST_SPEC)
    print(f"\n✅ 自測完成：{dest}")
    return 0


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass

    ap = argparse.ArgumentParser(description="拉烏金字塔｜Gemini 獨立檢驗腳本產生器 v1.0")
    sub = ap.add_subparsers(dest="cmd", required=True)

    for name, help_text in (("new", "產生 verify_<job>.py"), ("selftest", "內建自測")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--job", default="selftest_add" if name == "selftest" else None,
                       required=(name == "new"), help="任務名稱")
        p.add_argument("--out", required=True, help="輸出資料夾（通常是 <專案>/scripts/steps）")
        p.add_argument("--task-spec", default="", help="任務定義檔案路徑")
        p.add_argument("--task-text", default="", help="任務定義文字（與 --task-spec 二選一）")
        p.add_argument("--target", default=SELFTEST_TARGET if name == "selftest" else "",
                       help="要驗證的產物描述")
        p.add_argument("--model", default=DEFAULT_MODEL)
        p.add_argument("--key-file", default="")
        p.add_argument("--overwrite", action="store_true")
        p.set_defaults(func=cmd_new if name == "new" else cmd_selftest)

    a = ap.parse_args()
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
