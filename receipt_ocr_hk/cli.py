"""Command-line interface.

Usage:
    python -m receipt_ocr_hk.cli scan  receipt1.jpg [receipt2.png ...]
    python -m receipt_ocr_hk.cli scan  ./receipts/            # a folder
    python -m receipt_ocr_hk.cli scan  a.jpg --json out.json
    python -m receipt_ocr_hk.cli serve [--port 8765]           # web UI
    python -m receipt_ocr_hk.cli --mock                        # self-test

Everything runs locally; no image ever leaves the machine.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys

from .engines import get_engine, pick_language
from .extract import ReceiptFields, extract_fields

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
CSV_COLUMNS = ["file", "date", "merchant", "total", "currency", "raw_text"]

SAMPLE_OCR_TEXT = """旺角體育用品醫療中心
Metro Sports Physiotherapy
日期：2026年12月16日
物理治療 Physical Therapy x1  HK$1,200.00
總計 Total: HK$1,200.00
EPS 已付 Paid
多謝惠顧 Thank you
"""


def collect_images(paths: list[str]) -> list[str]:
    """Expand files/folders into a sorted list of image paths."""
    found: list[str] = []
    for path in paths:
        if os.path.isdir(path):
            for name in sorted(os.listdir(path)):
                if os.path.splitext(name)[1].lower() in IMAGE_EXTS:
                    found.append(os.path.join(path, name))
        elif os.path.isfile(path):
            found.append(path)
        else:
            print(f"跳過（找不到）：{path}", file=sys.stderr)
    return found


def row_of(filename: str, fields: ReceiptFields) -> dict:
    return {
        "file": filename,
        "date": fields.date,
        "merchant": fields.merchant,
        "total": fields.total,
        "currency": fields.currency,
        "raw_text": fields.raw_text.strip(),
    }


def write_csv(rows: list[dict], out) -> None:
    writer = csv.DictWriter(out, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    writer.writerows(rows)


def print_summary(rows: list[dict]) -> None:
    print(f"\n{'檔案 file':<28} {'日期 date':<12} {'商戶 merchant':<24} {'總額 total':>12}")
    print("-" * 80)
    for r in rows:
        print(f"{r['file']:<28} {r['date']:<12} {r['merchant']:<24} {r['total']:>12}")
    print(f"\n共處理 {len(rows)} 張單據。")


def cmd_scan(args: argparse.Namespace) -> int:
    images = collect_images(args.paths)
    if not images:
        print("沒有可處理的圖片。No images to process.", file=sys.stderr)
        return 2
    engine = get_engine(args.engine)
    lang = pick_language(engine, args.lang)
    print(f"OCR 引擎：{engine.name}，語言：{lang}", file=sys.stderr)

    rows = []
    for path in images:
        text = engine.image_to_text(path, lang)
        rows.append(row_of(os.path.basename(path), extract_fields(text)))

    if args.output:
        with open(args.output, "w", newline="", encoding="utf-8-sig") as fh:
            write_csv(rows, fh)
        print(f"CSV 已寫入：{args.output}", file=sys.stderr)
    else:
        buf = io.StringIO()
        write_csv(rows, buf)
        print("\n--- CSV ---")
        print(buf.getvalue())
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=2)
        print(f"JSON 已寫入：{args.json}", file=sys.stderr)
    print_summary(rows)
    return 0


def cmd_mock() -> int:
    """Self-test: run extraction on built-in sample OCR text (no binary)."""
    fields = extract_fields(SAMPLE_OCR_TEXT)
    rows = [row_of("sample-receipt.txt", fields)]
    print_summary(rows)
    buf = io.StringIO()
    write_csv(rows, buf)
    print("\n--- CSV ---")
    print(buf.getvalue())
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="receipt-ocr-hk",
        description="繁體中文單據 OCR（全離線）/ Traditional Chinese receipt OCR, fully offline.",
    )
    parser.add_argument("--mock", action="store_true",
                        help="用內置範例文字行一次抽取自測（毋須 Tesseract）")
    sub = parser.add_subparsers(dest="command")

    p_scan = sub.add_parser("scan", help="OCR 一張或多張單據圖片")
    p_scan.add_argument("paths", nargs="+", help="圖片檔案或資料夾")
    p_scan.add_argument("-o", "--output", help="輸出 CSV 路徑（預設印去 stdout）")
    p_scan.add_argument("--json", help="同時輸出 JSON 路徑")
    p_scan.add_argument("--engine", default="tesseract")
    p_scan.add_argument("--lang", default="chi_tra",
                        help="OCR 語言（預設 chi_tra，缺語言包會自動退回 eng）")

    p_serve = sub.add_parser("serve", help="啟動本機網頁介面（localhost）")
    p_serve.add_argument("--port", type=int, default=8765)
    p_serve.add_argument("--engine", default="tesseract")
    p_serve.add_argument("--lang", default="chi_tra")

    args = parser.parse_args(argv)
    if args.mock:
        return cmd_mock()
    if args.command == "scan":
        return cmd_scan(args)
    if args.command == "serve":
        from .web import serve

        return serve(port=args.port, engine_name=args.engine, lang=args.lang)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
