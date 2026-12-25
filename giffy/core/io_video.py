"""Video input — iterate frames as PIL RGB images.

Uses OpenCV's VideoCapture. Frames come back upright and in RGB so styles get
the same input shape as for still images.
"""

from __future__ import annotations

VIDEO_EXTS = (".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v")


def is_video(path):
    return path.lower().endswith(VIDEO_EXTS)


def frames(path, max_frames=None, stride=1):
    """Yield (index, PIL.Image RGB) for each frame. Also exposes .fps via attr.

    Returns a generator; read `frames.fps` is not possible on a generator, so
    callers use `open_video` below when they need fps up front.
    """
    cap, fps, total = open_video(path)
    try:
        i = 0
        kept = 0
        import cv2
        from PIL import Image
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if i % stride == 0:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                yield kept, Image.fromarray(rgb)
                kept += 1
                if max_frames and kept >= max_frames:
                    break
            i += 1
    finally:
        cap.release()


def open_video(path):
    """Return (capture, fps, frame_count). Raises SystemExit on failure."""
    import cv2
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise SystemExit(f"Could not open video: {path}")
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 0:
        fps = 24.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    return cap, fps, total
