# RaWu Py Pyramid — Project Rules (`AGENTS.md`)

> Author: RaWu (https://ugoodraul.com) | License: MIT
> Purpose: Standalone, cross-platform open-source repository for **RaWu Py Pyramid**.

## Core Engineering Rules
1. **Zero third-party runtime dependencies**: Everything in `core/`, `templates/`, and `tests/` MUST run on Python 3.10+ standard library only.
2. **Zero personal leaks (Red Line)**: Never commit personal local paths (`C:\AI\...`), server IPs, `.env`, API keys, or private business project names.
3. **Cross-platform parity**: Keep Windows (`.bat` + `schtasks` + Tkinter GUI) and macOS/Linux (`.sh` + `cron`) working cleanly.
4. **Test before finishing**: Any change to `core/` or `templates/` MUST pass:
   ```bash
   python -m compileall core templates examples tests
   python -m unittest discover -s tests -v
   ```

## Directory Map
- `core/`: `gatekeeper.py` (AST classifier + SHA-256 ledger + runner generator), `ui_launcher.py` (Tkinter GUI), `schedule_helper.py` (Task Scheduler / cron)
- `templates/`: Reusable `task_template.py` & `verify_template.py`
- `examples/demo_project/`: Out-of-the-box runnable UTF-8 demo
- `skills/rawu-py-pyramid/SKILL.md`: Portable AI Agent Skill
- `docs/`: `SOP_ZH_TW.md` & `poster_zh_tw.png`
- `tests/`: Automated unit & end-to-end test suite (also run by `.github/workflows/ci.yml`)
