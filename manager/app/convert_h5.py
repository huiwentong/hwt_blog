import os
import re
import base64
import binascii
import hashlib
import tempfile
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
# OSS pipeline: upload local images/videos via the shared media uploader
# ---------------------------------------------------------------------------

from urllib.parse import quote, unquote

from app.cos.media_upload import MEDIA_EXTS, upload_media_file

REMOTE_PREFIXES = (
    "http://", "https://", "//", "data:", "blob:",
    "mailto:", "javascript:", "tel:", "#",
)


def upload_and_replace_media(html: str, root_dir, upload_fn=None):
    """Upload local images/videos referenced by the H5 page and rewrite links.

    Every local ``src`` / ``href`` / ``poster`` / ``data-src`` /
    ``data-original`` attribute, ``srcset`` entry and CSS ``url(...)``
    reference pointing to a media file is uploaded through ``upload_fn``
    (defaults to the shared markdown/media uploader), then the reference is
    replaced with the returned public OSS URL.

    Base64 images/videos are uploaded by content hash. Remote URLs are left untouched.

    Args:
        html: H5 网页内容
        root_dir: H5 文件所在目录（用于解析相对路径）
        upload_fn: callable(local_path) -> url or None; 默认用公共 OSS 上传器

    Returns:
        (new_html, stats) - stats = {uploaded, reused, missing, failed}
    """
    if upload_fn is None:
        def upload_fn(p):
            return upload_media_file(p)

    root_dir = Path(root_dir).resolve()
    cache: dict[str, str] = {}
    stats = {"uploaded": 0, "reused": 0, "missing": [], "failed": []}

    def publish_inline(match):
        uri = match.group()
        if uri in cache:
            return cache[uri]
        ext = mimetypes.guess_extension(match[1].lower())
        if ext not in MEDIA_EXTS:
            return uri
        try:
            raw = base64.b64decode(match[2], validate=True)
        except binascii.Error:
            return uri
        name = hashlib.sha256(raw).hexdigest() + ext
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / name
            path.write_bytes(raw)
            url = upload_fn(str(path))
        if url:
            stats["uploaded"] += 1
        else:
            stats["failed"].append(name)
        cache[uri] = url or uri
        return cache[uri]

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

    def replace_ref(ref: str) -> str:
        if ref in cache:
            return cache[ref]
        path, looked_local = _resolve_local(ref)
        if path is None:
            if looked_local:
                cleaned = unquote(ref.split("#", 1)[0].split("?", 1)[0])
                if Path(cleaned).suffix.lower() in MEDIA_EXTS:
                    stats["missing"].append(ref)
            cache[ref] = ref
            return ref
        url = upload_fn(str(path))
        if url:
            stats["uploaded"] += 1
            cache[ref] = quote(url, safe=":/%")
        else:
            stats["failed"].append(ref)
            cache[ref] = ref
        return cache[ref]

    # quoted or unquoted attribute values
    attr_re = re.compile(
        r"(\b(?:src|href|poster|data-src|data-original|background)\s*=\s*)"
        r"(?:[\"']([^\"']*)[\"']|([^\s\"'>]+))",
        re.IGNORECASE,
    )
    srcset_re = re.compile(r"(\bsrcset\s*=\s*)([\"'])([^\"']*)\2", re.IGNORECASE)
    css_url_re = re.compile(r"url\(\s*([\"']?)([^)\"']+)\1\s*\)", re.IGNORECASE)

    def attr_sub(match):
        prefix = match.group(1)
        if match.group(2) is not None:
            raw = match.group(0)
            quote_char = raw[len(prefix):len(prefix) + 1]  # '"' or "'"
            return f"{prefix}{quote_char}{replace_ref(match.group(2))}{quote_char}"
        return f"{prefix}{replace_ref(match.group(3))}"

    def srcset_sub(match):
        prefix, quote_char, value = match.group(1), match.group(2), match.group(3)
        if "data:" in value.lower():
            return match.group(0)
        parts = []
        for item in value.split(","):
            item = item.strip()
            if not item:
                continue
            bits = item.split(None, 1)
            bits[0] = replace_ref(bits[0])
            parts.append(" ".join(bits))
        return f"{prefix}{quote_char}{', '.join(parts)}{quote_char}"

    def css_sub(match):
        quote_char, value = match.group(1), match.group(2)
        return f"url({quote_char}{replace_ref(value)}{quote_char})"

    html = re.sub(
        r"""data:((?:image|video)/[\w.+-]+);base64,([a-zA-Z0-9+/=]+)(?=[\s"'),>]|$)""",
        publish_inline, html, flags=re.IGNORECASE,
    )
    html = attr_re.sub(attr_sub, html)
    html = srcset_re.sub(srcset_sub, html)
    html = css_url_re.sub(css_sub, html)
    return html, stats
