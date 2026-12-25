# -*- coding: utf-8 -*-
"""【拉烏py驗證金字塔】核心守門與自動封存引擎 gatekeeper.py（v3.1）

位置：C:\\AI\\專案池\\_拉烏py驗證金字塔\\core\\gatekeeper.py
零外部套件（純 Python 標準函式庫）。

功能：
  1. classify  ：忽略註解自動掃描主腳本原始碼與檔名，精準判定 L1 / L2 / L3
  2. auto-seal ：依標準路徑嚴格驗證黃金樣本驗收單、獨立檢驗腳本與 L3 存證
                 → 封存真正三件套 SHA-256 帳本
                 → 自動產出專案根目錄 `執行_<job>.bat`（雙擊開 UI / CLI 與排程自動留存日誌）
                 → 強制自動導出專案根目錄 `海報_專案腳本結構.png`
  3. check     ：執行前強制攔截（未封存 / Hash 變動 / 過期 30 天 / L3 缺存證 → exit 1）
  4. run       ：先過守門員再執行腳本，同步即時輸出終端機與寫入 `verify/logs/<job>_YYYYMMDD.log`
  5. poster    ：手動重新導出專案根目錄 `海報_專案腳本結構.png`
  6. bypass    ：緊急繞過強制留痕至 `verify/bypass_log.jsonl`（純稽核紀錄，不自動放行 .bat）
"""
import argparse
import datetime as dt
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tokenize
from pathlib import Path

PYRAMID_CORE = Path(__file__).resolve().parent
UI_LAUNCHER = PYRAMID_CORE / "ui_launcher.py"
if str(PYRAMID_CORE) not in sys.path:
    sys.path.insert(0, str(PYRAMID_CORE))

L3_TRIGGER_RE = re.compile(
    r"("
    r"\b(?:payuni|payment|invoice|dns|sshd|password|wp-config|nginx)\b"
    r"|drop\s+table"
    r"|delete_all"
    r"|rm\s+-rf"
    r"|shutil\.rmtree\s*\("
    r"|\b301\b.{0,16}(?:redirect|轉址|moved)"
    r"|(?:redirect|轉址|status[_ ]?code\s*==?\s*|rewrite\s+[^\n]*\s+)301\b"
    r"|(?:金流|支付|電子發票|帳密|權限)"
    r")",
    re.IGNORECASE,
)

L2_TRIGGER_RE = re.compile(
    r"("
    r"--apply"
    r"|\b(?:mysqldump|put_object|delete_object|open_sftp)\b"
    r"|media\s+import"
    r"|requests\.(?:post|put|patch|delete)\s*\("
    r"|ALTER\s+USER"
    r"|UPDATE\s+\w+\s+SET"
    r"|INSERT\s+INTO"
    r"|DELETE\s+FROM"
    r"|\.(?:write_text|write_bytes|unlink|rename|replace)\s*\("
    r"|shutil\.(?:copy|copy2|copytree|move)\s*\("
    r"|os\.(?:remove|unlink|rename|replace)\s*\("
    r"|open\s*\([^)\n]*['\"][wax+]"
    r")",
    re.IGNORECASE,
)


def utf8_console():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def strip_python_comments(content: str) -> str:
    """精準移除 Python 註解（保留原始空白、字串與程式碼），避免註解文字造成 L3/L2 誤判。"""
    try:
        lines = content.splitlines(keepends=True)
        tokens = list(tokenize.generate_tokens(io.StringIO(content).readline))
        # 由後往前移除 COMMENT 區間，完全保留原有格式與排版
        for tok_type, _, (srow, scol), (erow, ecol), _ in reversed(tokens):
            if tok_type == tokenize.COMMENT and srow == erow:
                line = lines[srow - 1]
                lines[srow - 1] = line[:scol] + line[ecol:]
        return "".join(lines)
    except Exception:
        return "\n".join(line for line in content.splitlines() if not line.lstrip().startswith("#"))


def _rel_to(project: Path, p: Path) -> str:
    proj_res = project.resolve()
    p_res = p.resolve()
    if p_res.is_relative_to(proj_res):
        return str(p_res.relative_to(proj_res))
    return str(p_res)


# ============================================================
# 雙源檢查（v3.2）：執行腳本與檢驗腳本必須由不同模型產出
# ============================================================
MARK_RE = re.compile(r"#\s*GENERATED-BY:\s*([A-Za-z0-9._-]+)")
EXEC_SOURCE_DEFAULT = "deepseek"


def read_source_mark(p: Path) -> str:
    """讀腳本開頭 20 行內的 `# GENERATED-BY: <model>` 標記；沒有回空字串。"""
    if not p.is_file():
        return ""
    try:
        with open(p, encoding="utf-8", errors="ignore") as f:
            head = "".join(f.readline() for _ in range(20))
    except Exception:
        return ""
    m = MARK_RE.search(head)
    return m.group(1).strip().lower() if m else ""


def check_dual_source(
    project: Path,
    exec_script: Path,
    verify_script: Path,
    exec_source: str = "",
    require_mark: bool = True,
) -> tuple[bool, str]:
    """確認執行腳本與檢驗腳本來自不同模型（防止同一顆模型自己出題自己改考卷）。

    回傳 (ok, message)。require_mark=True 時，兩支腳本都必須帶來源標記。
    """
    exec_src = (exec_source or EXEC_SOURCE_DEFAULT).strip().lower()
    verify_src = read_source_mark(verify_script)

    if require_mark and not verify_src:
        return False, (
            f"⛔ 雙源檢查失敗：檢驗腳本 {verify_script.name} 缺少 `# GENERATED-BY: <model>` 標記。\n"
            f"   請用 core/gemini_verify_writer.py 產生，或手動補上第一行標記。"
        )

    if verify_src and verify_src == exec_src:
        return False, (
            f"⛔ 雙源檢查失敗：執行腳本與檢驗腳本同源（都是 {exec_src}）。\n"
            f"   自己出題自己改考卷等於沒有獨立驗證，禁止封存。\n"
            f"   請改用不同模型撰寫 verify_{verify_script.stem.replace('verify_', '')}.py。"
        )

    return True, f"✅ 雙源檢查通過：執行={exec_src}／檢驗={verify_src or '未標記(已放行)'}"


def auto_classify(project: Path, script_path: Path, extra_text: str = "") -> tuple[str, list[str]]:
    p = script_path if script_path.is_absolute() else (project / script_path).resolve()
    raw = p.read_text(encoding="utf-8", errors="ignore") if p.is_file() else ""
    code_text = strip_python_comments(raw) if p.suffix.lower() == ".py" else raw
    hay = f"{p.name}\n{extra_text}\n{code_text}"

    l3_hits = sorted({m.group(0).strip() for m in L3_TRIGGER_RE.finditer(hay)})
    if l3_hits:
        return "L3", [f"命中高風險關鍵字：{', '.join(l3_hits[:6])}"]

    l2_hits = sorted({m.group(0).strip() for m in L2_TRIGGER_RE.finditer(hay)})
    if l2_hits:
        return "L2", [f"命中批次/寫入操作：{', '.join(l2_hits[:6])}"]

    return "L1", ["純唯讀或輕量作業（未偵測到寫入／高風險操作）"]


def compute_bundle_hash(project: Path, files: list[str]) -> tuple[str, dict[str, str]]:
    if not files:
        raise SystemExit("❌ 必須指定至少一個要鎖定的檔案")
    per_file = {}
    h_all = hashlib.sha256()
    seen = set()
    resolved_items = []
    for raw in files:
        p = Path(raw)
        if not p.is_absolute():
            p = (project / p).resolve()
        else:
            p = p.resolve()
        if not p.is_file():
            raise SystemExit(f"❌ 找不到鎖定檔案：{p}")
        rel = _rel_to(project, p)
        if rel not in seen:
            seen.add(rel)
            resolved_items.append((rel, p))

    for rel, p in sorted(resolved_items, key=lambda x: x[0]):
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        per_file[rel] = digest
        h_all.update(f"{rel}:{digest}\n".encode("utf-8"))
    return h_all.hexdigest(), per_file


def validate_verify_report(rep: Path, expected_job: str) -> dict:
    try:
        rj = json.loads(rep.read_text(encoding="utf-8"))
    except Exception as e:
        raise SystemExit(f"⛔ 黃金樣本驗收單格式錯誤（非合法 JSON）：{rep}（{e}）")

    if not isinstance(rj, dict):
        raise SystemExit(f"⛔ 黃金樣本驗收單必須為 JSON 物件：{rep}")
    if rj.get("pass") is not True:
        raise SystemExit(f"⛔ 黃金樣本驗收單 {rep.name} 必須明確包含 \"pass\": true，禁止封存！")
    if rj.get("job") != expected_job:
        raise SystemExit(
            f"⛔ 黃金樣本驗收單 job 不符：檔案內為 {rj.get('job')!r}，預期為 {expected_job!r}，禁止跨任務借用！"
        )
    checks = rj.get("checks")
    if not isinstance(checks, list) or len(checks) == 0:
        raise SystemExit(f"⛔ 黃金樣本驗收單 {rep.name} 缺少非空的 checks 清單，禁止封存！")
    for idx, c in enumerate(checks, 1):
        if not isinstance(c, dict) or c.get("pass") is not True:
            raise SystemExit(f"⛔ 黃金樣本驗收單第 {idx} 項檢查未通過：{c}")
    return rj


def ledger_path(project: Path) -> Path:
    return project / "verify" / "ledger.json"


def load_ledger(project: Path) -> dict:
    p = ledger_path(project)
    if not p.exists():
        return {"version": "3.1", "entries": {}}
    return json.loads(p.read_text(encoding="utf-8"))


def save_ledger(project: Path, data: dict):
    p = ledger_path(project)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def generate_bat_and_meta(
    project: Path,
    job: str,
    level: str,
    script_rel: str,
    lock_files: list[str],
    default_args: str,
) -> Path:
    """產出專案根目錄 `執行_<job>.bat`（雙擊開 UI；帶參數時由 gatekeeper run 守門＋執行＋記日誌）。"""
    meta_path = project / "verify" / f"{job}_runner.json"
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta = {
        "version": "3.1",
        "job": job,
        "level": level,
        "project": str(project),
        "script": script_rel,
        "lock_files": lock_files,
        "default_args": default_args,
    }
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    bat_path = project / f"run_{job}.bat"
    sh_path = project / f"run_{job}.sh"
    gk = str(Path(__file__).resolve())
    ui = str(UI_LAUNCHER.resolve())

    bat = f"""@echo off
chcp 65001 >nul
cd /d "{project}"

REM 無參數（滑鼠雙擊）：啟動【拉烏py驗證金字塔】圖形化執行介面（UI）
if "%~1"=="" (
    python "{ui}" --meta "{meta_path}"
    exit /b %ERRORLEVEL%
)

REM 有參數（AI 交付終端機 / Windows 排程自動化）：由守門員檢查、直跑並寫入 verify\\logs 日誌
python -u "{gk}" run --meta "{meta_path}" -- %*
exit /b %ERRORLEVEL%
"""
    bat_path.write_bytes(bat.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))

    sh = f"""#!/usr/bin/env bash
# 拉烏py驗證金字塔｜通用執行檔（macOS / Linux）
# 無參數：開 UI；有參數：經守門員檢查後直跑並寫入 verify/logs
set -u
cd "{project}" || exit 1

if [ "$#" -eq 0 ]; then
    python3 "{ui}" --meta "{meta_path}"
    exit $?
fi

python3 -u "{gk}" run --meta "{meta_path}" -- "$@"
exit $?
"""
    sh_path.write_text(sh, encoding="utf-8")
    try:
        sh_path.chmod(0o755)
    except Exception:
        pass

    return bat_path


def verify_gate(
    project: Path,
    name: str,
    level: str,
    files: list[str],
    primary_script: str = "",
    action_text: str = "",
) -> tuple[bool, str]:
    """核心守門檢查，回傳 (ok, message)。供 cmd_check / cmd_run / UI 狀態燈共用。"""
    lvl = level.upper()
    scan_target = primary_script or (files[0] if files else "")
    if scan_target:
        auto_lvl, reasons = auto_classify(project, Path(scan_target), action_text)
        if auto_lvl == "L3" and lvl != "L3":
            lvl = "L3"

    if lvl == "L1":
        return True, f"✅ [L1 輕量檔] {name}：無自動閘門，直接放行。"

    data = load_ledger(project)
    entry = data.get("entries", {}).get(name)
    if not entry:
        return False, f"⛔ BLOCKED｜[{name}] 尚未封存帳本，禁止執行！"

    rank = {"L1": 1, "L2": 2, "L3": 3}
    if rank.get(entry.get("level", "L1"), 0) < rank[lvl]:
        return False, f"⛔ BLOCKED｜[{name}] 需求 {lvl}，但帳本僅封存 {entry.get('level')}！"

    try:
        cur_hash, _ = compute_bundle_hash(project, files)
    except SystemExit as e:
        return False, f"⛔ BLOCKED｜[{name}] {e}"

    if cur_hash != entry.get("bundle_hash"):
        return False, f"⛔ BLOCKED｜[{name}] 三件套檔案 Hash 已變動，請重跑黃金樣本並重新 auto-seal！"

    exp = dt.datetime.fromisoformat(entry["expires_at"])
    if dt.datetime.now() > exp:
        return False, f"⛔ BLOCKED｜[{name}] 帳本已於 {entry['expires_at']} 過期，請重新驗證樣本！"

    if lvl == "L3":
        ev = entry.get("review_evidence", "")
        if not ev or not Path(ev).exists():
            return False, f"⛔ BLOCKED｜[{name}] 缺少 L3 審查存證：{ev}"

    return True, f"✅ PASS｜[{name}]（{lvl}）三件套 Hash 吻合且有效至 {entry['expires_at']}，放行！"


def cmd_classify(a):
    project = Path(a.project).resolve()
    lvl, reasons = auto_classify(project, Path(a.script), a.action_text)
    print(json.dumps({"script": a.script, "level": lvl, "reasons": reasons}, ensure_ascii=False, indent=2))


def cmd_auto_seal(a):
    project = Path(a.project).resolve()
    script_p = Path(a.script)
    abs_script = script_p if script_p.is_absolute() else (project / script_p).resolve()
    if not abs_script.is_file():
        raise SystemExit(f"❌ 找不到執行腳本：{abs_script}")

    job = a.name or abs_script.stem
    script_rel = _rel_to(project, abs_script)
    lvl, reasons = auto_classify(project, abs_script, a.action_text)
    print(f"🔎 【拉烏py驗證金字塔 v3.1】自動判級 [{job}] → {lvl}（{'；'.join(reasons)}）")

    lock_files = [script_rel]

    if lvl == "L1":
        for ef in a.extra_files or []:
            if ef not in lock_files:
                lock_files.append(ef)
        bat = generate_bat_and_meta(project, job, "L1", script_rel, lock_files, a.apply_args)
        poster_path = export_project_poster(project)
        print(f"✅ L1 輕量任務不設自動閘門，已產出執行檔：{bat}")
        print(f"🖼️ 已強制導出專案腳本結構海報：{poster_path}")
        return

    # 1. 檢查獨立檢驗腳本 verify_<job>.py
    vscript = Path(a.verify_script) if a.verify_script else (project / "scripts" / "steps" / f"verify_{job}.py")
    if not vscript.is_absolute():
        vscript = (project / vscript).resolve()
    if not vscript.is_file():
        raise SystemExit(
            f"⛔ 找不到獨立檢驗腳本：{vscript}\n"
            f"   L2/L3 任務必須由獨立代理撰寫 scripts/steps/verify_{job}.py 並納入三件套鎖定。"
        )
    vscript_rel = _rel_to(project, vscript)

    # 1.5 雙源檢查：執行腳本與檢驗腳本不得同源（防自己出題自己改考卷）
    if not a.skip_dual_source:
        ok_dual, msg_dual = check_dual_source(
            project, abs_script, vscript, exec_source=a.exec_source, require_mark=not a.allow_unmarked_verify
        )
        print(("🔀 " if ok_dual else "") + msg_dual)
        if not ok_dual:
            raise SystemExit(msg_dual)
    else:
        print("⚠️ 已指定 --skip-dual-source，本次跳過雙源檢查（不建議，僅供舊案補封存）")


    # 2. 檢查並嚴格驗證黃金樣本驗收單
    golden_dir = project / "verify" / "golden"
    rep = Path(a.verify_report) if a.verify_report else (golden_dir / f"{job}_verify.json")
    if not rep.is_absolute():
        rep = (project / rep).resolve()
    if not rep.is_file():
        raise SystemExit(
            f"⛔ 找不到標準路徑的黃金樣本驗收單：{rep}\n"
            f"   請先對最刁鑽的 1~3 件樣本跑通「原因斷言 Fail → Apply → Pass」，並存至該路徑。"
        )
    validate_verify_report(rep, job)
    rep_rel = _rel_to(project, rep)

    # 組合真正三件套（主腳本 + 獨立檢驗腳本 + 黃金驗收單）
    for f in [vscript_rel, rep_rel]:
        if f not in lock_files:
            lock_files.append(f)

    # 3. L3 強制檢查並鎖定審查存證
    review_ev = ""
    if lvl == "L3":
        review_dir = project / "verify" / "review"
        if a.review_evidence:
            evp = Path(a.review_evidence)
            evp = evp if evp.is_absolute() else (project / evp).resolve()
        else:
            matches = sorted(review_dir.glob(f"{job}_review.*")) if review_dir.exists() else []
            evp = matches[-1] if matches else (review_dir / f"{job}_review.md")
        if not evp.is_file():
            raise SystemExit(
                f"⛔ 自動判為 L3 戰備檔，缺少標準審查存證：{evp}\n"
                f"   請放入跨模型審查／沙箱實測／真機截圖於 verify/review/{job}_review.* 後重跑。"
            )
        review_ev = str(evp)
        ev_rel = _rel_to(project, evp)
        if ev_rel not in lock_files:
            lock_files.append(ev_rel)

    for ef in a.extra_files or []:
        if ef not in lock_files:
            lock_files.append(ef)

    bundle_hash, per_file = compute_bundle_hash(project, lock_files)
    now = dt.datetime.now()
    exp = now + dt.timedelta(days=a.expires_days)
    data = load_ledger(project)
    data["version"] = "3.1"
    data["entries"][job] = {
        "level": lvl,
        "reasons": reasons,
        "primary_script": script_rel,
        "bundle_hash": bundle_hash,
        "files": per_file,
        "verify_script": vscript_rel,
        "verify_report": str(rep),
        "exec_source": (a.exec_source or EXEC_SOURCE_DEFAULT).lower(),
        "verify_source": read_source_mark(vscript) or "",
        "dual_source_checked": not a.skip_dual_source,
        "review_evidence": review_ev,
        "sealed_at": now.isoformat(timespec="seconds"),
        "expires_at": exp.isoformat(timespec="seconds"),
    }
    save_ledger(project, data)

    bat = generate_bat_and_meta(project, job, lvl, script_rel, lock_files, a.apply_args)
    poster_path = export_project_poster(project)
    print(f"✅ 已封存三件套 Hash 帳本 [{job}]（{lvl}｜鎖定 {len(per_file)} 檔｜{bundle_hash[:16]}...）")
    print(f"✅ 已產出通用執行檔（雙擊開 UI／帶參數直跑並記日誌）：{bat}")
    if poster_path:
        print(f"🖼️ 已導出專案腳本結構海報：{poster_path}")


def export_project_poster(project: Path):
    """呼叫 poster_generator 導出專案根目錄 `海報_專案腳本結構.png`。

    海報是「附加產物」：poster_generator 或 Pillow 不存在時（例如開源精簡安裝、
    CI 環境），只警告不中斷，封存本身仍然有效。回傳 Path 或 None。
    """
    try:
        import poster_generator
    except Exception as e:
        print(f"⚠️ 略過海報：poster_generator 或 Pillow 不可用（{e}）")
        return None
    try:
        return poster_generator.generate_project_poster(project)
    except Exception as e:
        print(f"⚠️ 略過海報：產生失敗（{e}）")
        return None


def cmd_poster(a):
    poster_path = export_project_poster(Path(a.project).resolve())
    print(f"🖼️ 已導出專案腳本結構海報：{poster_path}")


def cmd_check(a):
    project = Path(a.project).resolve()
    ok, msg = verify_gate(project, a.name, a.level, a.files, a.primary_script, a.action_text)
    print(msg)
    if not ok:
        raise SystemExit(1)


def cmd_run(a):
    """CLI 與排程專用入口：先過守門員，再即時串流執行並自動寫入 verify/logs/<job>_YYYYMMDD.log。"""
    meta = json.loads(Path(a.meta).read_text(encoding="utf-8"))
    project = Path(meta["project"]).resolve()
    job = meta["job"]
    level = meta["level"]
    script_rel = meta["script"]
    lock_files = meta["lock_files"]

    script_args = list(a.script_args or [])
    if script_args and script_args[0] == "--":
        script_args = script_args[1:]

    log_dir = project / "verify" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{job}_{dt.datetime.now().strftime('%Y%m%d')}.log"

    started = dt.datetime.now()
    header = f"\n{'=' * 60}\n[{started.isoformat(timespec='seconds')}] RUN {job} ({level}) args={script_args}\n{'=' * 60}\n"

    with open(log_path, "a", encoding="utf-8") as lf:
        def emit(line: str):
            sys.stdout.write(line)
            sys.stdout.flush()
            lf.write(line)
            lf.flush()

        lf.write(header)
        emit(f"=== [1/2] 拉烏金字塔守門檢查（{level}）===\n")
        ok, msg = verify_gate(project, job, level, lock_files, primary_script=script_rel)
        emit(msg + "\n")
        if not ok:
            emit("⛔ 守門檢查未通過，已中止執行！\n")
            raise SystemExit(1)

        emit(f"=== [2/2] 守門通過，啟動本機腳本：{script_rel} ===\n")
        cmd = [sys.executable, "-u", script_rel, *script_args]
        env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
        proc = subprocess.Popen(
            cmd,
            cwd=str(project),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            emit(line)
        rc = proc.wait()
        elapsed = (dt.datetime.now() - started).total_seconds()
        emit(f"[{dt.datetime.now().isoformat(timespec='seconds')}] EXIT={rc} ({elapsed:.1f}s)｜日誌：{log_path}\n")
        raise SystemExit(rc)


def cmd_bypass(a):
    if not a.reason or len(a.reason.strip()) < 4:
        raise SystemExit("❌ bypass 必須填寫 --reason（至少 4 字）")
    project = Path(a.project).resolve()
    p = project / "verify" / "bypass_log.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(
            json.dumps(
                {"time": dt.datetime.now().isoformat(timespec="seconds"), "name": a.name, "reason": a.reason.strip()},
                ensure_ascii=False,
            )
            + "\n"
        )
    print(f"⚠️ 已記錄緊急繞過至 {p}（本紀錄僅供稽核留痕，不自動解除 .bat 守門；緊急處理後請盡速重跑驗證並 auto-seal）")


def main():
    utf8_console()
    ap = argparse.ArgumentParser(description="【拉烏py驗證金字塔】核心守門引擎 v3.1")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_cl = sub.add_parser("classify", help="自動掃描腳本決定 L1 / L2 / L3")
    p_cl.add_argument("--project", default=".")
    p_cl.add_argument("--script", required=True)
    p_cl.add_argument("--action-text", default="")
    p_cl.set_defaults(func=cmd_classify)

    p_as = sub.add_parser("auto-seal", help="自動定級、嚴格驗收封存三件套並產出 `執行_<job>.bat`")
    p_as.add_argument("--project", default=".")
    p_as.add_argument("--script", required=True)
    p_as.add_argument("--name", default="")
    p_as.add_argument("--verify-script", default="")
    p_as.add_argument("--extra-files", nargs="*", default=[])
    p_as.add_argument("--verify-report", default="")
    p_as.add_argument("--review-evidence", default="")
    p_as.add_argument("--apply-args", default="--apply")
    p_as.add_argument("--action-text", default="")
    p_as.add_argument("--expires-days", type=int, default=30)
    p_as.add_argument("--exec-source", default="", help="執行腳本由哪個模型產出（預設 deepseek），用於雙源檢查")
    p_as.add_argument("--skip-dual-source", action="store_true", help="跳過雙源檢查（僅供舊案補封存）")
    p_as.add_argument("--allow-unmarked-verify", action="store_true", help="允許檢驗腳本無 GENERATED-BY 標記")
    p_as.set_defaults(func=cmd_auto_seal)

    p_chk = sub.add_parser("check", help="執行前強制守門檢查")
    p_chk.add_argument("--project", default=".")
    p_chk.add_argument("--name", required=True)
    p_chk.add_argument("--level", default="L2")
    p_chk.add_argument("--primary-script", default="")
    p_chk.add_argument("--files", nargs="+", required=True)
    p_chk.add_argument("--action-text", default="")
    p_chk.set_defaults(func=cmd_check)

    p_run = sub.add_parser("run", help="守門檢查＋執行腳本＋同步落盤日誌")
    p_run.add_argument("--meta", required=True, help="verify/<job>_runner.json 路徑")
    p_run.add_argument("script_args", nargs=argparse.REMAINDER)
    p_run.set_defaults(func=cmd_run)

    p_pos = sub.add_parser("poster", help="導出／更新專案根目錄 `海報_專案腳本結構.png`")
    p_pos.add_argument("--project", default=".")
    p_pos.set_defaults(func=cmd_poster)

    p_bp = sub.add_parser("bypass", help="緊急繞過留痕（純稽核）")
    p_bp.add_argument("--project", default=".")
    p_bp.add_argument("--name", required=True)
    p_bp.add_argument("--reason", required=True)
    p_bp.set_defaults(func=cmd_bypass)

    a = ap.parse_args()
    a.func(a)


if __name__ == "__main__":
    main()
