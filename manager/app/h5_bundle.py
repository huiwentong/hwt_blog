"""Collect the static files reachable from one HTML entry, without running scripts."""
import base64
import binascii
from dataclasses import dataclass, field
import hashlib
from html import unescape
from html.parser import HTMLParser
import mimetypes
from pathlib import Path
import re
from urllib.parse import unquote

from app.cos.media_upload import MEDIA_EXTS


HTML = {".html", ".htm"}
SCRIPT = {".js", ".mjs"}
FONTS = {".woff", ".woff2", ".ttf", ".otf", ".eot"}
TEXT = HTML | SCRIPT | {".css", ".json", ".webmanifest"}
STATIC = MEDIA_EXTS | TEXT | FONTS | {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".odp", ".ods",
    ".txt", ".csv", ".tsv", ".md", ".xml", ".mmd", ".zip", ".rar", ".7z", ".gz", ".tar",
    ".wasm", ".webvtt", ".vtt", ".srt", ".glb", ".gltf", ".bin", ".usd", ".usda", ".usdc",
    ".usdz", ".obj", ".fbx", ".stl", ".tif", ".tiff", ".apng", ".jxl", ".opus", ".weba",
    ".rtf", ".epub", ".pages", ".keynote", ".numbers", ".psd", ".ai", ".blend", ".exr",
}
ATTR = re.compile(
    r'''(?P<name>[^\s"'<>/=]+)\s*=\s*(?:"(?P<dq>[^"]*)"|'(?P<sq>[^']*)'|(?P<bare>[^\s>]+))'''
)
URL_ATTRS = {
    "src", "href", "xlink:href", "poster", "data-src", "data-original", "background",
    "data-href", "data-url", "data-image", "data-video", "data-poster", "data-background",
}
CSS_URL = re.compile(
    r'''/\*.*?\*/|(?:\burl\(\s*|@import\s+(?=["']))(?:"([^"]+)"|'([^']+)'|([^\s)'";]+))''', re.I | re.S
)
# Only consider whole, static string literals. Never evaluate imported code.
LITERAL = re.compile(r'''(\\?["'`])([^"'`\r\n<>]{1,1024}?)\1''')
MEDIA_DIR = re.compile(
    r'''["'`]((?:\.\.?/|/)?[\w.-][\w. /-]*?/)(?=["']\s*\+|\$\{)'''
)
JS_REQUEST = re.compile(r'''(?:\b(?:fetch|import|URL|Worker)\s*\(\s*|\b(?:from|import)\s+|\.src\s*=\s*)$''')
INLINE = re.compile(r"data:((?:image|video|audio)/[\w.+-]+);base64,([a-zA-Z0-9+/=]+)", re.I)


def read_text(path):
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            pass
    raise ValueError(f"无法识别编码，请另存为 UTF-8：{path.name}")


@dataclass
class Reference:
    start: int
    end: int
    target: Path | str | None  # Embedded data uses a content-addressed name.
    suffix: str = ""
    embed: bool = False
    script_src: bool = False
    attribute: tuple[int, int] | None = None


@dataclass
class Source:
    text: str
    refs: list[Reference] = field(default_factory=list)
    missing: set[str] = field(default_factory=set)

    def render(self, resolve):
        # Splice only URL spans. Preserve script text, whitespace, quoting and HTML entities.
        parts = []
        start = 0
        for ref in self.refs:
            url = resolve(ref) if ref.target is not None else ""
            left, right = ref.start, ref.end
            if url is None:
                # Excluded files must not leak a local URL or the original inline payload.
                if ref.attribute:
                    left, right = ref.attribute
                replacement = ">" if ref.script_src else ""
            else:
                replacement = f' src="{url}">' if ref.script_src else url
            parts.extend((self.text[start:left], replacement))
            start = right
        parts.append(self.text[start:])
        return "".join(parts)


class H5Bundle:
    def __init__(self, entry):
        self.entry = Path(entry).resolve(strict=True)
        self.root = self.entry.parent
        if self.entry.suffix.lower() not in HTML:
            raise ValueError("请选择 .html 或 .htm 入口文件")
        self.pages = []
        self.assets = []
        self.directories = {}
        self.inline = {}
        self.sources = {}
        # A script's fetch() resolves against the document, imports against the script.
        self._documents = {self.entry: self.root}
        pending = [self.entry]
        while pending:
            path = pending.pop()
            ext = path.suffix.lower()
            (self.pages if ext in HTML else self.assets).append(path)
            if ext not in TEXT:
                continue
            source = self.sources[path] = Source(read_text(path))
            scanner = _Scanner(self, path, source, self._documents[path])
            if ext in HTML:
                if not source.text.strip():
                    raise ValueError(f"空白页面：{path.relative_to(self.root)}")
                scanner.feed(source.text)
                scanner.close()
            elif ext == ".css":
                scanner.css(0, source.text)
            else:
                scanner.script(0, source.text)
            for ref in source.refs:
                target = ref.target
                if not isinstance(target, Path):
                    continue
                for item in self.directories.get(target, [target]):
                    if item not in self._documents:
                        self._documents[item] = item.parent if item.suffix.lower() in HTML else scanner.document
                        pending.append(item)

    @property
    def title(self):
        match = re.search(r"<title\b[^>]*>(.*?)</title>", self.sources[self.entry].text, re.I | re.S)
        return unescape(match[1].strip()) if match and match[1].strip() else self.entry.stem

    @property
    def missing(self):
        return {message for source in self.sources.values() for message in source.missing}

    @property
    def resource_count(self):
        return len(self.assets) + len(self.inline)

    @property
    def summary(self):
        size = sum(p.stat().st_size for p in self.pages + self.assets)
        return (f"{len(self.pages)} 个页面，{len(self.assets)} 个本地资源，"
                f"{len(self.inline)} 个内嵌资源，源文件共 {size / 1048576:.1f} MB")


class _Scanner(HTMLParser):
    def __init__(self, bundle, path, source, document):
        super().__init__(convert_charrefs=False)
        self.bundle = bundle
        self.path = path
        self.source = source
        self.document = document
        self.base = path.parent
        self.remote_base = False
        self.lines = [0] + [m.end() for m in re.finditer("\n", source.text)]

    def position(self):
        line, col = self.getpos()
        return self.lines[line - 1] + col

    def reference(self, start, raw, *, script=False, required=True, module=False, attribute=None):
        value = raw.strip() if script else unescape(raw.strip())
        end = start + len(raw)
        if value.lower().startswith("data:"):
            match = INLINE.fullmatch(value)
            if not match:
                return
            ext = mimetypes.guess_extension(match[1].lower())
            if ext not in MEDIA_EXTS:
                return
            try:
                data = base64.b64decode(match[2], validate=True)
            except binascii.Error:
                return
            key = hashlib.sha256(data).hexdigest() + ext
            self.bundle.inline[key] = data
            self.source.refs.append(Reference(start, end, key, attribute=attribute))
            return
        if self.remote_base or not value or "${" in value:
            return
        absolute = re.match(r"^(?:file:///|[a-z]:[/\\])", value, re.I)
        if not absolute and re.match(r"^(?:[a-z][\w+.-]*:|//|[?#])", value, re.I):
            return
        name = re.split(r"[?#]", value, 1)[0]
        suffix = re.search(r"[?#].*$", raw.strip())
        suffix = suffix[0] if suffix else ""
        local = unquote(name).replace("\\", "/")
        if absolute:
            local = re.sub(r"^file:///(?=[a-z]:)|^file://", "", local, flags=re.I)
        if local.startswith("//") or ":" in (local[2:] if absolute else local) or "\0" in local:
            return
        # Static exports sometimes ship api/items as a sibling items.json snapshot.
        snapshot = script and re.fullmatch(r"/?api/([^/?.]+)", local)
        if snapshot:
            local = snapshot[1] + ".json"
            required = False
        ext = Path(local).suffix.lower()
        if ext not in STATIC and (script or not local.endswith("/")):
            return
        if absolute:
            candidates = [Path(local)]
        elif local.startswith("/"):
            candidates = [self.bundle.root / local.lstrip("/")]
        elif script and not module and self.document != self.base:
            candidates = [self.document / local, self.base / local]
        else:
            candidates = [self.base / local]
        for candidate in candidates:
            path = candidate.resolve()
            if not path.is_relative_to(self.bundle.root):
                continue
            if local.endswith("/"):
                path = (path / "index.html").resolve()
            if (not path.is_relative_to(self.bundle.root) or path.suffix.lower() not in STATIC
                    or any(part.startswith(".") for part in path.relative_to(self.bundle.root).parts)):
                continue
            if path.is_file():
                # Browser fetch and font loading are subject to cross-origin restrictions.
                embed = (script and ext == ".json" and self.path.suffix.lower() != ".json") or ext in FONTS
                self.source.refs.append(Reference(start, end, path, suffix, embed, attribute=attribute))
                return
        if required and not local.endswith("/"):
            self.source.missing.add(f"{self.path.relative_to(self.bundle.root)} → {value}")

    def css(self, offset, text):
        for match in CSS_URL.finditer(text):
            if match.lastindex:
                self.reference(offset + match.start(match.lastindex), match[match.lastindex])

    def script(self, offset, text):
        if self.remote_base:
            return
        # Some galleries concatenate a filename at runtime, including inside JS-built markup.
        # Mirror only the direct media files in the referenced folder, never the whole project.
        for match in MEDIA_DIR.finditer(text):
            folder = match[1]
            base = self.bundle.root if folder.startswith("/") else self.document
            path = (base / folder.lstrip("/")).resolve()
            if not path.is_relative_to(self.bundle.root) or path == self.bundle.root:
                continue
            if not path.is_dir() or any(part.startswith(".") for part in path.relative_to(self.bundle.root).parts):
                self.source.missing.add(f"{self.path.relative_to(self.bundle.root)} → {folder}")
                continue
            if path not in self.bundle.directories:
                media = [
                    item for item in sorted(path.iterdir()) if not item.name.startswith(".")
                    and item.suffix.lower() in MEDIA_EXTS and not item.is_symlink() and item.is_file()
                ]
                if not media:
                    continue
                self.bundle.directories[path] = media
            self.source.refs.append(Reference(offset + match.start(1), offset + match.end(1), path))
        for match in LITERAL.finditer(text):
            value = match[2]
            before = text[max(0, match.start() - 60):match.start()]
            module = re.search(r"\b(?:from|import)\s*(?:\(\s*)?$", before)
            self.reference(offset + match.start(2), value, script=True,
                           required=bool(JS_REQUEST.search(before)), module=bool(module))
        self.source.refs.sort(key=lambda ref: ref.start)

    def handle_starttag(self, tag, attrs):
        offset = self.position()
        if tag == "script":
            options = dict(attrs)
            self.classic = (not {"async", "defer", "src"}.intersection(options)
                            and options.get("type", "") in ("", "text/javascript", "application/javascript"))
        for match in ATTR.finditer(self.get_starttag_text()):
            key = match["name"].lower()
            start = offset + match.start(match.lastindex)
            value = match[match.lastindex]
            if tag == "base" and key == "href":
                if re.match(r"^(?:[a-z][\w+.-]*:|//)", value, re.I):
                    self.remote_base = True
                    continue
                name = unquote(re.split(r"[?#]", unescape(value), 1)[0]).replace("\\", "/")
                if not name or name.startswith("//"):
                    continue
                base = self.bundle.root if name.startswith("/") else self.path.parent
                location = base / name.lstrip("/")
                self.document = self.base = location if name.endswith("/") else location.parent
                # All local references are made absolute. Keep fragments on this page.
                self.source.refs.append(Reference(start, start + len(value), None))
            elif key == "style":
                self.css(start, value)
            elif key.startswith("on"):
                self.script(start, value)
            elif key in {"srcset", "data-srcset", "imagesrcset"}:
                for item in re.finditer(r"(?:^|,)\s*(data:[^\s]+|[^\s,]+)", value):
                    self.reference(start + item.start(1), item[1])
            elif key in URL_ATTRS or (tag == "object" and key == "data"):
                self.reference(start, value, attribute=(offset + match.start(), offset + match.end()))

    def handle_data(self, data):
        if self.cdata_elem == "style":
            self.css(self.position(), data)
        elif self.cdata_elem == "script":
            start = self.position()
            count = len(self.source.refs)
            self.script(start, data)
            # Large standalone data scripts can exceed the proxy's per-page request limit.
            # A classic blocking script preserves the execution order of subsequent scripts.
            if self.classic and len(data) >= 256 * 1024 and len(self.source.refs) == count:
                raw = data.encode("utf-8")
                key = hashlib.sha256(raw).hexdigest() + ".js"
                self.bundle.inline[key] = raw
                self.source.refs.append(Reference(start - 1, start + len(data), key, script_src=True))
