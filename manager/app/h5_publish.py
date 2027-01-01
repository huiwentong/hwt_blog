"""Publish one linked H5 site using the existing page API and COS."""
import base64
import hashlib
import mimetypes
from pathlib import Path
import re
from urllib.parse import quote, urlsplit
from uuid import uuid4

from app.db_manager import ApiConflict
from app.h5_bundle import H5Bundle


MIME = {
    ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
    ".json": "application/json", ".svg": "image/svg+xml", ".ico": "image/x-icon",
    ".mp4": "video/mp4", ".webm": "video/webm", ".woff2": "font/woff2",
    ".woff": "font/woff", ".wasm": "application/wasm",
}


def mime_type(name):
    return MIME.get(Path(name).suffix.lower()) or mimetypes.guess_type(name)[0] or "application/octet-stream"


def page_slugs(bundle, group):
    if len(bundle.pages) == 1:
        name = re.sub(r"[^\w\s-]", "", bundle.entry.stem.lower())
        return {bundle.entry: re.sub(r"[\s_]+", "-", name).strip("-")[:90] or "h5-page"}

    # Keep sibling filenames (including .html) so scripts can derive e.g. page-02.html.
    slugs = {}
    used = set()
    for path in bundle.pages:
        folder = path.parent.relative_to(bundle.root).as_posix()
        prefix = group + "-"
        if folder != ".":
            prefix += hashlib.sha256(folder.encode()).hexdigest()[:10] + "-"
        name = re.sub(r"[^\w.-]", "-", path.name)
        slug = prefix + name
        if len(slug) > 100 or slug in used:
            slug = prefix + hashlib.sha256(path.name.encode()).hexdigest()[:20] + path.suffix
        slugs[path] = slug
        used.add(slug)
    return slugs


class H5Publisher:
    def __init__(self, bundle: H5Bundle, db, cos, progress=lambda *args: None):
        self.bundle = bundle
        self.db = db
        self.cos = cos
        self.progress = progress
        self.group = uuid4().hex[:16]
        self.slugs = page_slugs(bundle, self.group)
        self.api = urlsplit(db.base_url).path.rstrip("/") + "/tools/h5/"
        self.urls = {}
        self.embedded = {}
        self.uploaded = 0
        self.reused = 0
        self.resources = set(bundle.assets) | bundle.inline.keys() | bundle.directories.keys()
        self.total = len(bundle.pages) + bundle.resource_count

    def _data_url(self, target):
        if target in self.embedded and self.embedded[target] is None:
            raise ValueError(f"无法内嵌循环引用的资源，请配置 COS：{target}")
        if target not in self.embedded:
            self.embedded[target] = None
            if isinstance(target, str):
                data = self.bundle.inline[target]
            elif target in self.bundle.sources:
                data = self.bundle.sources[target].render(self._resolve).encode()
            else:
                data = target.read_bytes()
            encoded = base64.b64encode(data).decode("ascii")
            self.embedded[target] = f"data:{mime_type(str(target))};base64,{encoded}"
        return self.embedded[target]

    def _resolve(self, ref):
        if ref.target in self.slugs:
            url = self.api + quote(self.slugs[ref.target])
        elif ref.target not in self.resources:
            return None
        elif ref.embed or self.cos is None:
            url = self._data_url(ref.target)
            # A query is part of a data URL's payload and breaks base64 decoding.
            return url + (ref.suffix if ref.suffix.startswith("#") else "")
        else:
            url = self.urls[ref.target]
        return url + ref.suffix

    def _key(self, target):
        if isinstance(target, str):
            return "h5/assets/" + target
        source = self.bundle.sources.get(target)
        if target.parent in self.bundle.directories or (source and source.refs):
            # Allocate URLs before rendering to support circular imports and @import.
            relative = target.relative_to(self.bundle.root).as_posix()
            return f"h5/{self.group}/{relative}"
        if source:
            digest = hashlib.sha256(source.text.encode()).hexdigest()
        else:
            with target.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
        return f"h5/assets/{digest}/{target.name}"

    def _upload(self, target, key):
        if self.cos.file_exists(key):
            self.reused += 1
            return
        mime = mime_type(key)
        if isinstance(target, str):
            result = self.cos.upload_bytes(self.bundle.inline[target], key, mime)
        elif target in self.bundle.sources:
            data = self.bundle.sources[target].render(self._resolve).encode()
            result = self.cos.upload_bytes(data, key, mime)
        else:
            result = self.cos.upload_file(target, key, content_type=mime)
        if not result.success:
            raise RuntimeError(f"{key} 上传失败：{result.message}")
        self.uploaded += 1

    def publish(self):
        if self.bundle.missing:
            raise ValueError("以下依赖缺失或超出入口目录：\n" + "\n".join(sorted(self.bundle.missing)))
        if self.bundle.directories and self.cos is None:
            raise ValueError("动态媒体目录需要配置 COS 才能上传。")
        if self.cos is not None:
            for folder in self.bundle.directories:
                key = f"h5/{self.group}/{folder.relative_to(self.bundle.root).as_posix()}/"
                self.urls[folder] = quote(self.cos.get_file_url(key), safe=":/")
            keys = {}
            for target in [*self.bundle.assets, *self.bundle.inline]:
                self.progress("正在检查资源", 0, self.total)
                key = keys[target] = self._key(target)
                self.urls[target] = quote(self.cos.get_file_url(key), safe=":/")
            for index, (target, key) in enumerate(keys.items()):
                self.progress(f"正在上传 {Path(target).name}", index, self.total)
                self._upload(target, key)

        # Publish the entry last. On failure remove only pages created by this attempt.
        created = []
        try:
            for path in reversed(self.bundle.pages):
                self.progress(f"正在保存 {path.name}", self.total - len(self.slugs) + len(created), self.total)
                original = self.slugs[path]
                attempt = 1
                while True:
                    html = self.bundle.sources[path].render(self._resolve)
                    try:
                        created.append(self.db.add_h5_page(self.slugs[path], html))
                        break
                    except ApiConflict:
                        if len(self.slugs) > 1:
                            raise
                        attempt += 1
                        self.slugs[path] = f"{original}-{attempt}"
                        self.embedded.clear()
                        self.progress("正在重新分配入口链接", self.total - 1, self.total)
            self.progress("已保存入口页面", self.total, self.total)
        except Exception as exc:
            for page_id in reversed(created):
                try:
                    self.db.delete_h5_page(page_id)
                except Exception as cleanup:
                    exc.add_note(f"页面 {page_id} 未能撤回：{cleanup}")
            raise
        return f"{self.db.base_url}/tools/h5/{quote(self.slugs[self.bundle.entry])}"
