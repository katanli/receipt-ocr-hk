"""Unit tests for the extraction heuristics (no OCR binary needed)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from receipt_ocr_hk.extract import extract_date, extract_fields, extract_total

HK_RECEIPT = """旺角體育用品醫療中心
Metro Sports Physiotherapy
日期：2026年12月16日
物理治療 x1  HK$1,200.00
總計 Total: HK$1,200.00
EPS 已付
"""


def test_date_chinese_format():
    assert extract_date("日期：2026年12月16日") == "2026-12-16"


def test_date_iso_format():
    assert extract_date("Date: 2026-12-16") == "2026-12-16"


def test_date_day_first_format():
    # Hong Kong receipts commonly print DD/MM/YYYY
    assert extract_date("16/12/2026") == "2026-12-16"


def test_date_absent():
    assert extract_date("冇日期嘅單") == ""


def test_total_keyword_line():
    total, currency = extract_total(HK_RECEIPT)
    assert total == "1200.00"
    assert currency == "HKD"


def test_total_picks_grand_total_not_smaller_items():
    text = "茶餐廳\n餐牌 A 餐 $58.00\n加一服務費 $5.80\n合計 $63.80\n"
    total, _ = extract_total(text)
    assert total == "63.80"


def test_total_fallback_largest_plausible():
    text = "某商店\n商品一 120.00\n商品二 340.50\n電話 91234567\n"
    total, _ = extract_total(text)
    assert total == "340.50"  # phone number must not win


def test_merchant_is_first_line():
    fields = extract_fields(HK_RECEIPT)
    assert fields.merchant == "旺角體育用品醫療中心"
    assert fields.date == "2026-12-16"
    assert fields.total == "1200.00"
