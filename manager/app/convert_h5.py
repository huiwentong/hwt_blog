import os
import re
import base64
import mimetypes
from pathlib import Path

IMAGE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".svg",
    ".ico",
}


def file_to_data_uri(path: Path) -> str:
    """转换图片为 base64 data uri"""
    mime, _ = mimetypes.guess_type(path)
    if not mime:
        mime = "application/octet-stream"
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{mime};base64,{data}"


def replace_image_reference(
    html: str,
    root_dir
) -> str:
    root_dir = Path(root_dir).resolve()
    def replace(match):
        prefix = match.group(1)
        src = match.group(2)
        # 跳过网络资源
        if src.startswith(
            (
                "http://",
                "https://",
                "data:",
                "//"
            )
        ):
            return match.group(0)
        image_path = (
            root_dir / src
        ).resolve()
        if not image_path.exists():
            print(
                f"[missing] {image_path}"
            )
            return match.group(0)
        if image_path.suffix.lower() not in IMAGE_EXTENSIONS:
            return match.group(0)
        print(
            f"[embed] {src}"
        )
        data_uri = file_to_data_uri(
            image_path
        )
        return (
            f'{prefix}{data_uri}"'
        )

    # img src
    html = re.sub(
        r'(\s(?:src|href)\s*=\s*["\'])([^"\']+)',
        replace,
        html
    )


    # css url()
    def css_replace(match):
        src = match.group(1)
        if src.startswith(
            (
                "http://",
                "https://",
                "data:"
            )
        ):
            return match.group(0)
        image_path = (
            root_dir / src
        ).resolve()
        if not image_path.exists():
            print(
                f"[missing] {image_path}"
            )
            return match.group(0)
        print(
            f"[embed css] {src}"
        )
        return (
            "url("
            + file_to_data_uri(image_path)
            + ")"
        )
    html = re.sub(
        r'url\(["\']?([^)"\']+)["\']?\)',
        css_replace,
        html
    )
    return html


def convert_h5(h5_path:str, out_name = None) -> str:
    h5_file = Path(h5_path)
    html = h5_file.read_text(encoding="utf-8")
    result = replace_image_reference(html,str(h5_file.parent))
    if out_name:
        output = h5_file.with_name(out_name)
        output.write_text(result,encoding="utf-8")
        print(f"done: {output}")
        return ''
    else:
        return result

# ---------------------------------------------------------------------------
# OSS (Tencent COS) pipeline: upload local images/videos and replace refs
# ---------------------------------------------------------------------------

from urllib.parse import quote, unquote

H5_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".bmp", ".avif"}
H5_VIDEO_EXTS = {".mp4", ".webm", ".ogv", ".mov", ".m4v", ".mkv", ".avi"}
H5_AUDIO_EXTS = {".mp3", ".wav", ".ogg", ".m4a", ".flac", ".aac"}

REMOTE_PREFIXES = (
    "http://", "https://", "//", "data:", "blob:",
    "mailto:", "javascript:", "tel:", "#",
)


def _media_folder(ext: str) -> str | None:
    """Map a file extension to the COS sub folder name."""
    if ext in H5_IMAGE_EXTS:
        return "pictures"
    if ext in H5_VIDEO_EXTS:
        return "movies"
    if ext in H5_AUDIO_EXTS:
        return "music"
    return None


def upload_and_replace_media(html: str, root_dir, cos, slug: str):
    """Upload local images/videos referenced by the H5 page to COS.

    All local ``src`` / ``href`` / ``poster`` / ``srcset`` attributes and CSS
    ``url(...)`` references pointing to image/video/audio files are uploaded
    to ``h5/<slug>/<pictures|movies|music>/<filename>`` on COS, then the
    references are rewritten to the public COS URLs. Remote / data: / anchor
    references are left untouched.

    Args:
        html: H5 网页内容
        root_dir: H5 文件所在目录（用于解析相对路径）
        cos: CosClient 实例
        slug: H5 页面 slug，用于 COS 路径分组

    Returns:
        (new_html, stats) - stats 含 uploaded / reused / missing / failed
    """
    root_dir = Path(root_dir).resolve()
    cache: dict[str, str] = {}
    stats = {"uploaded": 0, "reused": 0, "missing": [], "failed": []}

    def _is_remote(ref: str) -> bool:
        r = ref.strip().lower()
        return not r or r.startswith(REMOTE_PREFIXES)

    def _resolve_local(ref: str):
        """Return (path_or_None, looked_local)."""
        if _is_remote(ref):
            return None, False
        cleaned = unquote(ref.split("#", 1)[0].split("?", 1)[0]).strip()
        if not cleaned:
            return None, False
        p = Path(cleaned)
        if not p.is_absolute():
            p = root_dir / cleaned.lstrip("/\\")
        try:
            p = p.resolve()
        except OSError:
            return None, True
        return (p if p.is_file() else None), True

    def _public_url(key: str) -> str:
        # percent-encode spaces / non-ASCII chars for a strictly valid URL
        return quote(cos.get_file_url(key), safe=":/")

    def _upload(path: Path):
        folder = _media_folder(path.suffix.lower())
        if folder is None:
            return None
        key = f"h5/{slug}/{folder}/{path.name}"
        try:
            if cos.file_exists(key):
                stats["reused"] += 1
                return _public_url(key)
            result = cos.upload_file(str(path), key)
            if result.success:
                stats["uploaded"] += 1
                return _public_url(key)
            stats["failed"].append(f"{path.name}: {result.message}")
        except Exception as exc:  # network / credential errors
            stats["failed"].append(f"{path.name}: {exc}")
        return None

    def replace_ref(ref: str) -> str:
        if ref in cache:
            return cache[ref]
        path, looked_local = _resolve_local(ref)
        if path is None:
            if looked_local:
                cleaned = unquote(ref.split("#", 1)[0].split("?", 1)[0])
                if _media_folder(Path(cleaned).suffix.lower()):
                    stats["missing"].append(ref)
            cache[ref] = ref
            return ref
        url = _upload(path)
        cache[ref] = url or ref
        return cache[ref]

    attr_re = re.compile(
        r"(\b(?:src|href|poster|data-src|data-original)\s*=\s*)([\"'])([^\"']*)\2",
        re.IGNORECASE,
    )
    srcset_re = re.compile(r"(\bsrcset\s*=\s*)([\"'])([^\"']*)\2", re.IGNORECASE)
    css_url_re = re.compile(r"url\(\s*([\"']?)([^)\"']+)\1\s*\)", re.IGNORECASE)

    def attr_sub(match):
        prefix, quote, value = match.group(1), match.group(2), match.group(3)
        return f"{prefix}{quote}{replace_ref(value)}{quote}"

    def srcset_sub(match):
        prefix, quote, value = match.group(1), match.group(2), match.group(3)
        parts = []
        for item in value.split(","):
            item = item.strip()
            if not item:
                continue
            bits = item.split(None, 1)
            bits[0] = replace_ref(bits[0])
            parts.append(" ".join(bits))
        return f"{prefix}{quote}{', '.join(parts)}{quote}"

    def css_sub(match):
        quote, value = match.group(1), match.group(2)
        return f"url({quote}{replace_ref(value)}{quote})"

    html = attr_re.sub(attr_sub, html)
    html = srcset_re.sub(srcset_sub, html)
    html = css_url_re.sub(css_sub, html)
    return html, stats
