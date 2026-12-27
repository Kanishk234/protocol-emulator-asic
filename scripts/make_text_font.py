#!/usr/bin/env python3
"""Draw fpga/pynq-z2/text_font.mem: the characters 0x20 to 0x5F, 64 x 128 pixels each, one line of pixels per row.

    python scripts/make_text_font.py DejaVuSansMono-Bold.ttf     # needs Pillow. The font's license allows this use
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / 'fpga/pynq-z2/text_font.mem'
font = ImageFont.truetype(sys.argv[1], 104)
rows = []
for code in range(0x20, 0x60):
    cell = Image.new('L', (64, 128), 0)
    ImageDraw.Draw(cell).text((32, 102), chr(code), font=font, fill=255, anchor='ms')
    data = cell.point(lambda level: 255 * (level > 127)).convert('1').tobytes()
    rows += [data[i:i + 8].hex() for i in range(0, len(data), 8)]
OUT.write_text('\n'.join(rows) + '\n')
