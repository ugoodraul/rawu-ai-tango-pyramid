# RaWu AI-Tango-Pyramid (`rawu-py-pyramid`)｜拉烏 py 驗證金字塔

[![CI](https://github.com/ugoodraul/rawu-py-pyramid/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-a8825a.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20Only)-4a9e6c.svg)](#)

> **It takes two to tango · Interceptable · Verifiable · Rollback-Ready**
> A zero-dependency, three-tier verification & local-runner framework for AI-generated Python automation scripts (**v1.1.0 / Guide v3.4**).
> **AI designs and cross-verifies blindly. Your local terminal executes (0 AI tokens). Humans own the direction.**
>
> *Part of the RaWu Open-Source Trilogy*: **RaWu AI-Tango-Pyramid** *(this repo)* · **[RaWu AI-Playground](https://github.com/ugoodraul/rawu-ai-playground)** *(local multi-AI workspace governance)* · **RaWu Essay2Video-NoCloud** *(upcoming)*.

![Architecture Poster](docs/poster_zh_tw.png)

---

## Why RaWu Py Pyramid? (English Overview)

AI coding agents write Python scripts fast—and fail just as fast in ways that *look* completely plausible:
1. **Self-validation bias**: The same model that wrote a subtle bug will rationalize it during review.
2. **False passes**: Checking `exit 0` or `HTTP 200` misses silent failures (e.g., uploading a brand logo to 169 products instead of real product photos).
3. **Token burn**: Using high-tier LLMs to run repetitive batch operations wastes quota and money.

**RaWu Py Pyramid** solves this with a practical, zero-dependency Python standard-library toolkit:
- **AST + Heuristic Risk Classifier (`L1 / L2 / L3`)**: L1 read-only scripts run with zero friction; L2/L3 require pre-coding 3–5 line alignment and dual-model verification. Scans script AST calls (`shutil.rmtree`, `os.remove`, `chmod`, etc.) and domain keywords (`payment`, `invoice`, `dns`, `nginx`, `DROP TABLE`, etc.) while ignoring comment noise—automatically escalating high-risk scripts to `L3` (with least-privilege isolation and hard-blocked unattended writes).
- **Dual-Model Blind Verification (`core/gemini_verify_writer.py`)**: Executor (`# GENERATED-BY: <model-a>`) and strictly read-only verifier (`# GENERATED-BY: gemini-api`, seeing spec only—never executor code) MUST come from different models, tested via **Fault Injection (Before-Fail → Apply → After-Pass)**. `gatekeeper.py` hard-blocks same-model self-verification.
- **Hard-Gate Evolution Law (v3.4)**: *Text is a reminder; a check is a wall.* If a mistake occurs twice, stop bloating rule files—promote it into a deterministic check and spend AI quota on independent verification first.
- **Three-Piece SHA-256 Ledger Lock (`verify/ledger.json`)**: Locks script + config + sample files together. If a single byte changes after sealing—or after 30 days—execution is **hard-blocked** until re-verified.
- **One Runner, Three Modes**: `gatekeeper.py auto-seal` generates `run_<job>.bat` (Windows) and `run_<job>.sh` (macOS/Linux):
  - **Double-click** → launches a zero-dependency **Tkinter GUI** to pick input files/folders and run `Dry-Run` or `Apply`.
  - **CLI mode** → pass `--input <path> --apply` directly from terminal or an AI agent (0 rewrite tokens).
  - **Scheduled automation** → register with Windows Task Scheduler (`core/schedule_helper.py`) or `cron` using `--auto-pick --apply`.

---

## 為什麼需要【拉烏 py 驗證金字塔】？（繁體中文簡介）

> **核心理論**：驗證的價值不在於「通過」，而在於能證明 **「它真的會抓錯」**。一個永遠 Pass 的驗收腳本比沒有驗收更危險，因為它製造了假安全感。

### 三階段自動化路線
1. **第一步｜產出通用腳本 SOP**：對 AI 下達前綴「用拉烏金字塔」→ 對齊需求 → 寫通用 `scripts/steps/<job>.py` → 獨立代理寫唯讀 `verify_<job>.py` → 刁鑽樣本跑通 `Before Fail → Apply → After Pass` → `gatekeeper.py auto-seal` 自動判級封存並產出 **`run_<job>.bat`（Windows UI＋CLI）** 與 **`run_<job>.sh`（macOS/Linux）**。
2. **第二步｜日常重複執行（0 AI 額度）**：
   - ① 對 AI 說「請用 `xx` 腳本跑 `oo` 來源」→ AI 直接交付終端機跑。
   - ② 滑鼠雙擊 `run_<job>.bat` → 跳出深色圖形視窗選檔案／資料夾 → 點「先預演」或「正式執行」（自動先過 Hash 守門員）。
3. **第三步｜排程無人值守自動化**：透過 `core/schedule_helper.py` 註冊 Windows 工作排程器（或輸出 Unix `cron`），搭配 `--auto-pick` 定時主動篩選來源並獨立複驗產出成品。

完整中文操作規範請見：[docs/SOP_ZH_TW.md](docs/SOP_ZH_TW.md)

---

## 30-Second Quickstart

Requires **Python 3.10+** (zero `pip install` needed).

```bash
# 1. Clone the repository
git clone https://github.com/ugoodraul/rawu-py-pyramid.git
cd rawu-py-pyramid

# 2. Run the full built-in test suite
python -m unittest discover -s tests -v

# 3. Try the included demo project end-to-end
cd examples/demo_project

# Step A: Prove the verifier catches missing/bad output (MUST FAIL)
python scripts/steps/verify_demo_process.py --job demo_process --target missing.json

# Step B: Run the task on a UTF-8 sample file
python scripts/steps/demo_process.py --input "data/sample_utf8_測試.txt" --apply

# Step C: Verify the real generated output (PASS -> writes verify/golden/demo_process_verify.json)
python scripts/steps/verify_demo_process.py --job demo_process --target <generated_output_json>

# Step D: Auto-classify, seal SHA-256 ledger, and generate run_demo_process.bat / .sh
python ../../core/gatekeeper.py auto-seal --project . --script scripts/steps/demo_process.py
```

---

## Platform Support & Honest Limitations

| Capability | Windows | macOS / Linux |
|---|---|---|
| `core/gatekeeper.py` (AST classify, SHA-256 ledger, bypass log) | Full | Full |
| Generated Runner (`run_<job>.bat` / `run_<job>.sh`) | Full (`.bat` + `PYTHONUTF8=1`) | Full (`.sh` executable) |
| `core/ui_launcher.py` (Tkinter GUI) | Full (built-in) | Works when `python3-tk` is installed |
| `core/schedule_helper.py` | Registers Windows Task Scheduler (`schtasks`) | Prints ready-to-paste `crontab` line |

**Honest Boundaries (What This Tool Does NOT Pretend to Solve):**
- **Static classification is heuristic**, not formal verification: you can always manually escalate any task using `--min-level L2` or `--min-level L3` (monotonic: can escalate, never downgrade).
- **Cannot prevent wrong requirements**: Verification proves code matches the specification; product direction and UX judgment always belong to humans.
- **L3 unattended scheduling**: Do not schedule destructive or live payment/DNS writes unattended overnight—have scheduled L3 jobs output to a staging/review folder for final human approval.

---

## AI Agent Skill Integration

Copy [`skills/rawu-py-pyramid/SKILL.md`](skills/rawu-py-pyramid/SKILL.md) into your coding agent's skills directory (Antigravity, Claude Code, Cursor, etc.) so any prompt prefixed with **"用拉烏金字塔"** or **"use rawu-py-pyramid"** automatically runs the full 6-step SOP.

---

## Maintenance & License

Shared **As-Is** from real-world production workflows—contributions and bug reports are welcome, though immediate issue response is not guaranteed.

**MIT License** — Copyright (c) 2026 **RaWu** ([https://ugoodraul.com](https://ugoodraul.com)).
