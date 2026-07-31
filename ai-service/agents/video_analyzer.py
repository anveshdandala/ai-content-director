"""
agents/video_analyzer.py

Pure cv2 utilities for extracting key frames from a video file.
No LLM logic here — just file I/O and frame sampling.

Guards against cv2 not being installed so the server starts cleanly
even when opencv-python-headless hasn't been pip-installed yet.
"""

import base64

try:
    import cv2
    _CV2_ENABLED = True
except ImportError:
    _CV2_ENABLED = False


def get_frame_count(duration_seconds: float) -> int:
    """Return how many frames to sample, scaled to video duration."""
    if duration_seconds <= 15:
        return 4
    elif duration_seconds <= 30:
        return 6
    elif duration_seconds <= 60:
        return 8
    elif duration_seconds <= 180:
        return 12
    else:
        return 15  # cap — diminishing returns beyond this


def extract_key_frames(video_path: str) -> tuple[list[str], float]:
    """
    Extract evenly-spaced key frames from a video file.

    Returns:
        (list_of_base64_jpg_strings, duration_in_seconds)

    Raises:
        RuntimeError if cv2 is not installed or the file cannot be opened.
    """
    if not _CV2_ENABLED:
        raise RuntimeError(
            "opencv-python-headless is not installed. "
            "Run: pip install opencv-python-headless"
        )

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"cv2 could not open video file: {video_path}")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    duration = total_frames / fps

    n_frames = get_frame_count(duration)

    frames: list[str] = []
    for i in range(n_frames):
        frame_pos = int((total_frames / n_frames) * i)
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_pos)
        ret, frame = cap.read()
        if ret:
            _, buffer = cv2.imencode(".jpg", frame)
            frames.append(base64.b64encode(buffer).decode("utf-8"))

    cap.release()
    return frames, duration
