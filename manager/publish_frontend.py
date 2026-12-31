"""Publish frontend image/video assets after npm run build, then rebuild with the verified URLs."""
import hashlib
import json
import mimetypes
from pathlib import Path

import requests

from app.cos.media_upload import IMAGE_EXTS, VIDEO_EXTS, get_cos_client

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
DIST = FRONTEND / "dist"
CACHE = "public, max-age=31536000, immutable"
MIME = {
    ".svg": "image/svg+xml", ".webp": "image/webp", ".avif": "image/avif",
    ".mp4": "video/mp4", ".webm": "video/webm", ".mov": "video/quicktime",
    ".mkv": "video/x-matroska", ".m4v": "video/mp4", ".ogv": "video/ogg",
}


def files(folder):
    for path in sorted(folder.rglob("*")):
        if path.is_file() and not path.is_symlink() and path.suffix.lower() in IMAGE_EXTS | VIDEO_EXTS:
            yield path


def key_for(path):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return f"frontend/{digest}{path.suffix.lower()}"


def publish(cos, session, path, key):
    url = cos.get_file_url(key)
    mime = MIME.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0]
    if not mime:
        raise ValueError(f"Unknown media type: {path.name}")
    response = session.head(url, timeout=15)
    if response.status_code == 404:
        cos.client.upload_file(
            Bucket=cos.bucket, Key=key, LocalFilePath=str(path), EnableMD5=True,
            ContentType=mime, CacheControl=CACHE,
        )
        response = session.head(url, timeout=15)
    response.raise_for_status()
    if (response.status_code != 200
            or int(response.headers["Content-Length"]) != path.stat().st_size
            or response.headers["Content-Type"].split(";")[0] != mime
            or "immutable" not in response.headers.get("Cache-Control", "")):
        raise RuntimeError(f"Public COS metadata mismatch: {path.name}")
    print(f"Verified {path.name} ({path.stat().st_size} bytes)")
    return url


def main():
    if not (DIST / "index.html").is_file():
        raise SystemExit("Run npm run build in frontend first")
    cos = get_cos_client()
    published = {}
    urls = {}
    with requests.Session() as session:
        # Include unreferenced design assets without duplicating files emitted by Vite.
        for folder in [DIST, FRONTEND / "src/assets"]:
            for path in files(folder):
                key = key_for(path)
                if key not in urls:
                    urls[key] = publish(cos, session, path, key)
                if folder == DIST:
                    published[path.relative_to(DIST).as_posix()] = urls[key]
    manifest = FRONTEND / "cos-media.json"
    manifest.write_text(json.dumps(published, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Verified {len(urls)} objects, mapped {len(published)} build files. Rebuild frontend.")


if __name__ == "__main__":
    main()
