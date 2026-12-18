"""Generate a synthetic sample receipt image for demos/tests.

Usage: python tools/make_sample.py [output.png]
Requires a CJK font; set RECEIPT_FONT to override the path.
"""

import os
import sys

from PIL import Image, ImageDraw, ImageFont

LINES = [
    "旺角體育用品醫療中心",
    "Metro Sports Physiotherapy",
    "日期：2026年12月16日",
    "物理治療 x1   HK$1,200.00",
    "總計 Total: HK$1,200.00",
    "EPS 已付 Paid",
    "多謝惠顧 Thank you",
]

FONT_CANDIDATES = [
    os.environ.get("RECEIPT_FONT", ""),
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "C:\\Windows\\Fonts\\msjh.ttc",
]


def main() -> int:
    out = sys.argv[1] if len(sys.argv) > 1 else "examples/sample-receipt.png"
    font_path = next((p for p in FONT_CANDIDATES if p and os.path.exists(p)), None)
    if font_path is None:
        print("找不到 CJK 字型，請用 RECEIPT_FONT 指定。", file=sys.stderr)
        return 1
    font = ImageFont.truetype(font_path, 34)
    img = Image.new("RGB", (900, 60 + 58 * len(LINES)), "white")
    draw = ImageDraw.Draw(img)
    for i, line in enumerate(LINES):
        draw.text((40, 30 + 58 * i), line, fill="black", font=font)
    img.save(out)
    print(f"範例單據已生成：{out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
