"""Timestamped contact sheet of a video, for choosing rear/front/overlay segments."""
from __future__ import annotations
from pathlib import Path
import cv2
from PIL import Image, ImageDraw


def contact_sheet(video: Path, out: Path, every: float = 0.5, width: int = 160, cols: int = 15):
    cap = cv2.VideoCapture(str(video)); fps = cap.get(cv2.CAP_PROP_FPS); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    ims = []
    t = 0.0
    while t * fps < n:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps)); ok, f = cap.read()
        if not ok:
            break
        im = Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)); im = im.resize((width, int(im.height * width / im.width)))
        d = ImageDraw.Draw(im); d.rectangle((0, 0, 44, 14), fill="black"); d.text((2, 1), f"{t:.1f}s", fill="yellow")
        ims.append(im); t += every
    w, h = ims[0].size; rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, h * rows))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % cols) * w, (i // cols) * h))
    sheet.save(out, quality=80)
    return out
