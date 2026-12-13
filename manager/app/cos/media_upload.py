"""Shared media uploader for the manager app.

Extracted from the markdown-article upload flow so that articles, the media
tab and the H5 import all use exactly the same OSS (Tencent COS) logic.

Upload layout on COS:
    media/pictures/<filename>   images
    media/movies/<filename>     videos
    media/music/<filename>      audio

Existing objects are reused (no duplicate upload).
"""

import os

from app.cos.cos_client import CosClient

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico", ".bmp", ".avif"}
VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".m4v", ".ogv", ".flv"}
AUDIO_EXTS = {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac"}
MEDIA_EXTS = IMAGE_EXTS | VIDEO_EXTS | AUDIO_EXTS

_client = None


def get_cos_client() -> CosClient:
    """Return a shared CosClient.

    Credentials come from ``app/cos/config.json`` (SecretId/SecretKey).
    As a fallback the environment variables ``TENCENT_COS_SECRET_ID`` and
    ``TENCENT_COS_SECRET_KEY`` are used.

    Raises the original exception when no credentials are available.
    """
    global _client
    if _client is not None:
        return _client
    try:
        _client = CosClient.from_config()
    except Exception:
        secret_id = os.environ.get("TENCENT_COS_SECRET_ID")
        secret_key = os.environ.get("TENCENT_COS_SECRET_KEY")
        if not secret_id or not secret_key:
            raise
        _client = CosClient(secret_id=secret_id, secret_key=secret_key)
    return _client


def media_folder(ext: str) -> str | None:
    """Map a file extension to the COS sub folder (None for non-media)."""
    ext = ext.lower()
    if ext in AUDIO_EXTS:
        return "music"
    if ext in VIDEO_EXTS:
        return "movies"
    if ext in IMAGE_EXTS:
        return "pictures"
    return None


def upload_media_file(file_path: str, cos: CosClient | None = None) -> str | None:
    """Upload one media file to COS and return its public URL.

    Returns None when the file is not a media file, the upload fails or COS
    is not configured. Errors are printed to stderr-ish console for debugging.
    """
    base_name = os.path.basename(file_path)
    folder = media_folder(os.path.splitext(base_name)[1])
    if folder is None:
        return None
    try:
        cos = cos or get_cos_client()
        cos_key = f"media/{folder}/{base_name}"
        if cos.file_exists(cos_key):
            print(f"[COS] already exists, reuse: {cos_key}")
            return cos.get_file_url(cos_key)
        result = cos.upload_file(file_path, cos_key)
        if result.success:
            print(f"[COS] uploaded: {cos_key}")
            return cos.get_file_url(cos_key)
        print(f"[COS] upload failed for {base_name}: {result.message}")
        return None
    except Exception as e:
        print(f"[COS] upload error for {base_name}: {type(e).__name__}: {e}")
        return None
