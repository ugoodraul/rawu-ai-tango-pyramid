# 【RaWu AI-Tango-Pyramid (`rawu-py-pyramid`)｜拉烏 py 驗證金字塔】標準作業規範 SOP（v1.1.0／指南 v3.4 開源通用版）

> **作者**：RaWu ([https://ugoodraul.com](https://ugoodraul.com))｜**授權**：MIT
> **核心演進律（v3.4）**：**文字是提醒，檢查是擋住**；同一錯犯第 2 次不再往規則檔加字，改寫成確定性程式檢查；AI 額度大頭優先留給獨立盲測驗證。L1（唯讀／不動資料 `.py`）免寫驗收腳本直接放行；以下 6 步適用於 L2／L3。

---

## 一、標準專案固定路徑（環境無關，跨專案通用）

```text
<your-project>/
├── scripts/steps/<job>.py              ← 通用任務腳本（--input / --auto-pick / --limit / --dry-run / --apply）
├── scripts/steps/verify_<job>.py       ← 獨立唯讀驗收腳本（由獨立代理撰寫，不共用主腳本邏輯）
├── verify/
│   ├── golden/<job>_verify.json        ← 黃金樣本 PASS 驗收單（L2/L3 封存依據）
│   ├── review/<job>_review.*           ← L3 跨模型審查／沙箱紀錄／真機截圖存證
│   ├── ledger.json                     ← 三件套 SHA-256 帳本（自動維護）
│   ├── bypass_log.jsonl                ← 緊急繞過稽核紀錄
│   └── <job>_runner.json               ← UI 啟動器設定檔（自動產出）
├── run_<job>.bat                       ← ★ Windows 一鍵執行檔（雙擊開 UI／帶參數直走終端機與排程）
└── run_<job>.sh                        ← ★ macOS / Linux 一鍵執行檔
```

---

## 二、第一步：產出「通用 py ＋ 執行啟動檔」的 6 步 SOP

1. **先定級並 3～5 行複述對齊**：確認 L2 或 L3（L3 須落實憑證與最小權限隔離），動手寫碼前用 3～5 行白話複述輸入來源、預期產出、驗收標準與紅線，待確認再開工。
2. **依範本寫通用執行腳本** `scripts/steps/<job>.py`：
   - 參考 `templates/task_template.py`，頂端標記 `# GENERATED-BY: <model-a>`。
   - `dry-run`（預設）與 `apply` **必須共用同一條邏輯**，只在最後寫入行加開關；寫前自動備份。
3. **以不同模型盲測產出唯讀驗收腳本** `scripts/steps/verify_<job>.py`：
   - 透過 `core/gemini_verify_writer.py` 只看規格書產出（標記 `# GENERATED-BY: gemini-api`），不看主腳本實作；`gatekeeper.py` 會在封存時硬擋同源或無標記。
   - 檢查真實內容特徵（檔案大小、尺寸、MD5/SHA-256、HTTP 內容、DB 欄位、外部獨立信源）。
4. **刁鑽樣本交叉驗證（故障注入／Before 原因斷言 Fail → Apply → After Pass）**：
   - 樣本專挑邊界情況（中文／空白檔名、特大檔、空值）。
   - 修正型任務先對未修復狀態跑出「指定業務原因的 FAIL」；新增型任務故意餵壞資料確認驗證腳本會亮紅燈。
   - 實寫 1～3 件樣本 → 重跑驗收腳本輸出 `verify/golden/<job>_verify.json`（`"pass": true`）。
5. **自動判級、封存三件套 Hash 並產出跨平台啟動檔**：
   ```bash
   python <pyramid-dir>/core/gatekeeper.py auto-seal --project . --script scripts/steps/<job>.py
   ```
   - 透過 Python `ast`＋關鍵字自動判級 `L1 / L2 / L3`（支援 `--min-level` 手動升級，只升不降）。
   - 過關即封存 `verify/ledger.json` 並產出 `run_<job>.bat` 與 `run_<job>.sh`。
6. **交付成品**：通用 `scripts/steps/<job>.py` ＋ 一鍵執行檔 `run_<job>.bat`（及 `.sh`）。

---

## 三、第二步：日常重複執行（0 AI 重寫額度）

- **方式 ①（命令列／AI 轉交終端機）**：
  ```bash
  # Windows
  run_<job>.bat --input "path/to/data" --apply
  # macOS / Linux
  ./run_<job>.sh --input "path/to/data" --apply
  ```
- **方式 ②（雙擊圖形化 UI）**：
  - 雙擊 `run_<job>.bat` → 開啟深色 Tkinter 視窗 → 選取檔案或資料夾（或勾選 `--auto-pick`）→ 點「Dry-Run」或「Verify Gate & Apply」。

---

## 四、第三步：排程無人值守自動化

```bash
# Windows（預演確認，加 --apply 正式註冊工作排程器）；macOS/Linux 會印出 crontab 範本
python <pyramid-dir>/core/schedule_helper.py register \
  --task-name Pyramid_<job>_Daily \
  --runner ./run_<job>.bat \
  --schedule DAILY --time 09:00 --args "--auto-pick --apply"
```

> ⚠️ **排程安全原則**：L1／L2 任務可全自動無人值守產出；涉及正式站切換、金流、權限或不可逆刪除的 **L3 任務**，排程僅應產出到待審資料夾，保留人類最後放行。

---

## 五、六大執行鐵律
1. **大量重複交本機終端機**（重複 ≥ 3 次或 ≥ 10 筆才建自動閘門，避免過度工程）。
2. **`dry-run` 與 `apply` 共用同一套邏輯 ＋ 備份必驗還原**。
3. **故障注入 ＋ Fail 原因斷言**（杜絕永遠 Pass 的橡皮圖章）。
4. **內容特徵驗證 ＋ 外部獨立信源**（防 Soft 404 與沉默失敗）。
5. **刁鑽樣本 → 10% 小批視覺對比 → 全量**。
6. **跨廠商獨立審查 ＋ 人類方向拍板**。
