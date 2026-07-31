"""
routes/media.py

Shared media utilities used by both /guide and /validate routes:
  - get_image_base64  — normalise a URL or base64 string to a raw b64 string
  - download_video    — fetch a video URL to a named temp file
"""

import base64
import os
import tempfile
import urllib.request


def get_image_base64(image_input: str | None) -> str | None:
    """
    Given a URL or a base64 string, return a clean base64 image data string.
    - URL  → download and re-encode as base64.
    - data URL (base64,...) → strip the prefix.
    - Already raw base64 → return as-is.
    Returns None if input is falsy or if the download fails.
    """
    if not image_input:
        return None

    if image_input.startswith("http://") or image_input.startswith("https://"):
        try:
            req = urllib.request.Request(image_input, headers={"User-Agent": "AI-Service-Client"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                return base64.b64encode(resp.read()).decode("utf-8")
        except Exception as e:
            print(f"[media] Error fetching image from URL: {e}")
            return None

    # Strip data URL prefix if present (e.g. "data:image/png;base64,<data>")
    if "," in image_input:
        parts = image_input.split(",", 1)
        if len(parts) > 1 and "base64" in parts[0]:
            return parts[1].strip()

    return image_input.strip()


def download_video(url: str) -> str:
    """
    Download a video URL to a named temp file.

    Returns the temp file path.
    The caller is responsible for deleting it (use try/finally).
    Raises on any network or I/O error.
    """
    suffix = os.path.splitext(url.split("?")[0])[-1] or ".mp4"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AI-Service-Client"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            tmp.write(resp.read())
        tmp.close()
        return tmp.name
    except Exception:
        tmp.close()
        os.unlink(tmp.name)
        raise
