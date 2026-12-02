"""Report PDFs store their phase images in an arbitrary internal order; frames must follow page layout."""
import numpy as np
import pymupdf as fitz
from PIL import Image
from gaitkit.report_frames import extract_frames


def test_frames_follow_page_position_not_storage_order(tmp_path):
    # 32 frames, each a flat grey whose level encodes its intended position (page, row, column).
    doc = fitz.open()
    expected = []
    for page_no in range(4):
        page = doc.new_page(width=600, height=850)
        slots = [(r, c) for r in range(2) for c in range(4)]
        for r, c in reversed(slots):          # insert in reverse, so storage order != layout order
            k = page_no * 8 + r * 4 + c
            png = tmp_path / f"src_{k}.png"
            Image.fromarray(np.full((1280, 720, 3), 5 + 7 * k, np.uint8)).save(png)
            x0, y0 = 30 + c * 140, 120 + r * 300 + (3 if c % 2 else 0)   # small y jitter within a row
            page.insert_image(fitz.Rect(x0, y0, x0 + 110, y0 + 195), filename=str(png))
        expected += [5 + 7 * (page_no * 8 + i) for i in range(8)]
    pdf = tmp_path / "report.pdf"; doc.save(pdf)
    frames = extract_frames(pdf, tmp_path / "out")
    got = [int(np.asarray(Image.open(f))[640, 360, 0]) for f in frames]
    assert got == expected
