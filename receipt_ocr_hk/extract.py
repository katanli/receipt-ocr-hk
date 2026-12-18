"""Heuristic field extraction for Traditional Chinese receipts.

Pure functions over OCR text — no OCR engine needed here, which is what
makes this module unit-testable and reusable by both the CLI and the
web UI.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class ReceiptFields:
    date: str = ""          # normalised ISO date, e.g. 2026-12-16
    merchant: str = ""      # 商戶名稱 (heuristic: first meaningful line)
    total: str = ""         # 總金額 as a plain number string, e.g. "1200.00"
    currency: str = ""      # e.g. "HKD"
    raw_text: str = field(default="", repr=False)


# --- 日期 date ---------------------------------------------------------------

_DATE_PATTERNS = [
    # 2026年12月16日 / 2026年12月16號
    (re.compile(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*[日號]"),
     ("y", "m", "d")),
    # 2026-12-16 / 2026/12/16 / 2026.12.16
    (re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})"), ("y", "m", "d")),
    # 16/12/2026 / 16-12-2026 / 16.12.2026  (day-first, as used in Hong Kong)
    (re.compile(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})"), ("d", "m", "y")),
]


def extract_date(text: str) -> str:
    """Find the first plausible date and normalise it to YYYY-MM-DD."""
    for pattern, order in _DATE_PATTERNS:
        for match in pattern.finditer(text):
            parts = dict(zip(order, (int(g) for g in match.groups())))
            y, m, d = parts["y"], parts["m"], parts["d"]
            if 2000 <= y <= 2099 and 1 <= m <= 12 and 1 <= d <= 31:
                return f"{y:04d}-{m:02d}-{d:02d}"
    return ""


# --- 總金額 total --------------------------------------------------------------

_TOTAL_KEYWORDS = (
    "總計", "總額", "合計", "應付金額", "應付", "總金額", "實付",
    "total", "amount due", "grand total", "balance due",
)
_AMOUNT_RE = re.compile(
    r"(?:HK\$|HKD|\$|＄|¥|￥)?\s*([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{1,2})|[0-9]+(?:\.[0-9]{1,2})?)\s*(?:元|HKD)?"
)
_CURRENCY_HINTS = (
    ("HK$", "HKD"), ("HKD", "HKD"), ("＄", "HKD"), ("$", "HKD"),
    ("¥", "CNY"), ("￥", "CNY"), ("元", "HKD"),
)


def _amounts_in(line: str) -> list[float]:
    values = []
    for m in _AMOUNT_RE.finditer(line):
        try:
            values.append(float(m.group(1).replace(",", "")))
        except ValueError:
            continue
    return values


def extract_total(text: str) -> tuple[str, str]:
    """Return (total, currency).

    Strategy: prefer an amount on a line carrying a total keyword
    （總計/合計/Total…); otherwise take the largest plausible amount on
    the receipt — on real receipts the grand total is almost always the
    biggest number (phone numbers / receipt numbers are excluded by
    requiring a decimal part or a currency hint for bare large numbers).
    """
    lines = [ln.strip() for ln in text.splitlines()]
    currency = ""
    for hint, code in _CURRENCY_HINTS:
        if hint in text:
            currency = code
            break

    # 1) keyword lines first — take the last amount on the best line
    for line in lines:
        low = line.lower()
        if any(kw in line or kw in low for kw in _TOTAL_KEYWORDS):
            amounts = _amounts_in(line)
            if amounts:
                return _fmt(amounts[-1]), currency

    # 2) fallback: largest plausible amount anywhere
    candidates: list[float] = []
    for line in lines:
        for m in _AMOUNT_RE.finditer(line):
            raw = m.group(1)
            has_decimal = "." in raw
            has_currency = any(h in m.group(0) for h, _ in _CURRENCY_HINTS)
            try:
                value = float(raw.replace(",", ""))
            except ValueError:
                continue
            # Skip long digit strings (phone / receipt / member numbers)
            if not has_decimal and not has_currency and value >= 100000:
                continue
            if 0 < value < 10_000_000:
                candidates.append(value)
    if candidates:
        return _fmt(max(candidates)), currency
    return "", currency


def _fmt(value: float) -> str:
    return f"{value:.2f}"


# --- 商戶 merchant -------------------------------------------------------------

_SKIP_LINE = re.compile(
    r"(收據|receipt|invoice|發票|歡迎光臨|多謝|thank|tel|電話|地址|address)",
    re.IGNORECASE,
)


def extract_merchant(text: str) -> str:
    """Heuristic: the merchant name is usually the first prominent line."""
    for line in text.splitlines():
        line = line.strip(" \t*#=--_")
        if len(line) < 2:
            continue
        if _SKIP_LINE.search(line):
            continue
        if extract_date(line):          # a line that is just a date
            continue
        if re.fullmatch(r"[0-9\s:./-]+", line):  # pure numbers / time
            continue
        return line
    return ""


def extract_fields(raw_text: str) -> ReceiptFields:
    total, currency = extract_total(raw_text)
    return ReceiptFields(
        date=extract_date(raw_text),
        merchant=extract_merchant(raw_text),
        total=total,
        currency=currency,
        raw_text=raw_text,
    )
