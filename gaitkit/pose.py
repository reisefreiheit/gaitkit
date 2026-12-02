"""Pose tracking with YOLO11-pose, cached per (video, model, fps, crop).

Runs on the Apple GPU (MPS) when available, else CUDA, else CPU.
Output: array (frames, 17, 3) of COCO keypoints (x, y, confidence) in source-pixel coordinates
(crop offset added back), for the largest person in each frame; NaN where nobody was found.
"""
from __future__ import annotations
import hashlib, json, time
from pathlib import Path
import numpy as np

DEFAULT_MODEL = "yolo11m-pose.pt"


def pick_device(prefer: str | None = None) -> str:
    if prefer:
        return prefer
    try:
        import torch
        if torch.backends.mps.is_available():
            return "mps"
        if torch.cuda.is_available():
            return "cuda:0"
    except Exception:
        pass
    return "cpu"


def _file_hash(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def cache_path(cache_dir: Path, video: Path, model: str, fps: int, crop) -> Path:
    key = json.dumps([_file_hash(video), Path(model).name, fps, crop], sort_keys=True)
    return cache_dir / f"{video.stem}-{hashlib.sha1(key.encode()).hexdigest()[:12]}.npy"


def run_pose(video: Path, fps: int = 30, crop=None, model: str = DEFAULT_MODEL, device: str | None = None,
             cache_dir: Path = Path("cache"), batch: int = 16, verbose: bool = True) -> np.ndarray:
    import cv2
    cache_dir.mkdir(parents=True, exist_ok=True)
    cp = cache_path(cache_dir, video, model, fps, crop)
    if cp.exists():
        return np.load(cp)
    from ultralytics import YOLO
    dev = pick_device(device)
    net = YOLO(model)
    cap = cv2.VideoCapture(str(video))
    src_fps = cap.get(cv2.CAP_PROP_FPS) or fps
    stride = max(1, round(src_fps / fps))
    if abs(src_fps / stride - fps) > 0.5:
        raise ValueError(f"{video.name}: source {src_fps:.2f} fps can't be subsampled evenly to {fps} fps")
    x0, y0 = (crop[0], crop[1]) if crop else (0, 0)
    out, buf, i, t0 = [], [], 0, time.time()

    def flush():
        if not buf:
            return
        for r in net.predict(buf, device=dev, verbose=False, conf=0.3):
            if r.keypoints is None or len(r.keypoints.xy) == 0:
                out.append(np.full((17, 3), np.nan)); continue
            b = r.boxes.xywh.cpu().numpy(); k = int(np.argmax(b[:, 2] * b[:, 3]))
            xy = r.keypoints.xy[k].cpu().numpy().astype(float); c = r.keypoints.conf[k].cpu().numpy()
            xy[:, 0] += x0; xy[:, 1] += y0
            out.append(np.c_[xy, c])
        buf.clear()

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i % stride == 0:
            if crop:
                x, y, w, h = crop
                frame = frame[y:y + h, x:x + w]
            buf.append(frame)
            if len(buf) >= batch:
                flush()
        i += 1
    flush()
    kp = np.array(out)
    np.save(cp, kp)
    if verbose:
        print(f"  pose: {video.name} {len(kp)} frames on {dev} in {time.time() - t0:.0f} s")
    return kp
