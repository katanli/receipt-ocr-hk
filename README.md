# receipt-ocr-hk — 繁體中文單據 OCR 掃描程式

將收據、醫療單據、發票相片，自動辨認出 **日期、商戶、總金額**，整理成 CSV／Excel 格式。
**全程離線**：所有 OCR 都喺你自己部電腦行，單據圖片唔會上傳去任何伺服器——處理保險索償、
報銷呢類私人單據嗰陣，呢點最重要。

提供兩種用法：

- **網頁介面**（推薦）：拖入單據相片 → 即時睇到抽取結果 → 可喺表格直接修改 → 一鍵下載 CSV
- **命令列（CLI）**：批量處理成個資料夾嘅單據，輸出 CSV／JSON，方便接駁其他流程

## 安裝

前置：Python 3.10+，以及 Tesseract OCR 本體連繁體中文語言包：

```bash
# macOS
brew install tesseract tesseract-lang

# Ubuntu / Debian
sudo apt install tesseract-ocr tesseract-ocr-chi-tra

# Windows：裝 UB-Mannheim 版 Tesseract，安裝時剔選 Chinese (Traditional)
# https://github.com/UB-Mannheim/tesseract/wiki
```

然後：

```bash
git clone https://github.com/katanli/receipt-ocr-hk.git
cd receipt-ocr-hk
pip install -r requirements.txt
```

> 如果冇裝繁中語言包，程式會出警告並自動退回英文 OCR——中文單據準確率會大幅下降，
> 強烈建議裝返 `chi_tra`。

## 用法

### 網頁介面

```bash
python -m receipt_ocr_hk.cli serve          # 預設 http://127.0.0.1:8765
python -m receipt_ocr_hk.cli serve --port 9000
```

開瀏覽器去上面條網址，拖入單據相片就得。Server 只綁 localhost，唔會對外開放。

### 命令列

```bash
# 單張 / 多張
python -m receipt_ocr_hk.cli scan receipt1.jpg receipt2.png -o out.csv

# 成個資料夾批量處理，同時出 JSON
python -m receipt_ocr_hk.cli scan ./receipts/ -o out.csv --json out.json

# 冇裝 Tesseract 都可以試抽取邏輯（用內置範例文字）
python -m receipt_ocr_hk.cli --mock
```

## 輸出格式

CSV 欄位：`file, date, merchant, total, currency, raw_text`

```csv
file,date,merchant,total,currency
sample-receipt.png,2026-12-16,旺角體育用品醫療中心,1200.00,HKD
```

抽取規則（啟發式）：

- **日期**：支援 `2026-12-16`、`16/12/2026`、`2026年12月16日` 等格式，統一輸出 ISO 日期
- **總金額**：優先搵「總計／合計／應付／Total」嗰行嘅金額；搵唔到就攞全張單最大嘅合理金額
  （會避開電話號碼、單據編號呢類長數字）
- **商戶**：取第一行有意義嘅文字（一般單據商戶名都印喺最頂）

範例見 `examples/`（範例 OCR 文字、預期 CSV；`tools/make_sample.py` 可生成範例單據圖）。

## 測試

```bash
pip install pytest
python -m pytest tests/ -q
```

## 路線圖 Roadmap

- [ ] 手寫欄位辨認（例如手寫日期、簽名旁註記）——會先裁切放大再辨認，唔肯定就留空，唔亂估
- [ ] 醫療收據專用格式（診所收據、物理治療收據欄位）
- [ ] PaddleOCR 引擎（程式已用 engine 抽象層，換引擎唔使改抽取邏輯）
- [ ] 批量去重、按月份自動分表

## 已知限制（老實講）

- 抽取係規則式啟發，唔係 AI 模型：版面太亂、影得太斜／太矇嘅單，日期或金額可能抽錯或抽唔到，
  所以網頁介面先可以即場人手改——重要用途（索償、報稅）請務必核對原文
- 手寫字暫時唔支援（喺路線圖上面）
- Tesseract 對繁中印刷體效果最好；熱感紙單據退色會影響準確率

## 授權

MIT — 見 [LICENSE](LICENSE)。

---

# receipt-ocr-hk — Traditional Chinese Receipt OCR (English)

Turn photos of receipts, medical bills and invoices into a tidy CSV with
**date, merchant and total** extracted automatically. **Fully offline**:
OCR runs entirely on your own machine — receipt images are never uploaded
anywhere, which matters when the documents are insurance claims or
expense records.

Two ways to use it:

- **Web UI** (recommended): drag & drop receipt photos, review the
  extracted fields in an editable table, download the CSV
- **CLI**: batch-process a whole folder of receipts to CSV/JSON

## Install

Prerequisites: Python 3.10+ and Tesseract OCR with the Traditional
Chinese language pack (`chi_tra`):

```bash
# macOS
brew install tesseract tesseract-lang
# Ubuntu / Debian
sudo apt install tesseract-ocr tesseract-ocr-chi-tra
# Windows: UB-Mannheim Tesseract build, tick "Chinese (Traditional)"
```

```bash
git clone https://github.com/katanli/receipt-ocr-hk.git
cd receipt-ocr-hk
pip install -r requirements.txt
```

If `chi_tra` is missing the tool warns you and falls back to English OCR
(accuracy on Chinese receipts drops sharply — install the pack).

## Usage

```bash
# Web UI (localhost only)
python -m receipt_ocr_hk.cli serve

# CLI: files or a folder
python -m receipt_ocr_hk.cli scan receipt1.jpg ./receipts/ -o out.csv --json out.json

# Self-test of the extraction logic without Tesseract
python -m receipt_ocr_hk.cli --mock
```

Output columns: `file, date, merchant, total, currency, raw_text`.
Dates are normalised to ISO format (`2026-12-16`, `16/12/2026` and
`2026年12月16日` are all understood). The total prefers the amount on a
總計／合計／Total line, otherwise the largest plausible amount on the
receipt (long digit strings such as phone/receipt numbers are excluded).

## Honest limitations

Extraction is rule-based heuristics, not an AI model: skewed or blurry
photos can produce wrong or missing fields — always verify against the
original for claims/tax use (the web UI lets you edit fields inline for
exactly this reason). Handwriting is not supported yet (on the roadmap,
along with medical-receipt layouts and a PaddleOCR engine — the code
already abstracts the OCR backend behind an `OCREngine` interface).

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 Katan Li (katanli).
