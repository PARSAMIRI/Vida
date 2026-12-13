"""کارگرهای پس‌زمینه برای دریافت اطلاعات و دانلود (ویدیو، صدا، عکس) با yt-dlp."""

import copy
import re
import shutil
import urllib.parse
import urllib.request
from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QImage, QPainter

USER_AGENT = "Mozilla/5.0"
_ANSI = re.compile(r"\x1b\[[0-9;]*m")

IMAGE_EXTS = {"jpg", "jpeg", "png", "webp", "gif", "bmp", "avif", "heic"}
IMAGE_FORMATS = ("original", "jpg", "png", "webp")
MAX_ITEMS = 12  # حداکثر تعداد مورد در یک پست چندتایی (carousel / آلبوم)

MISSING_YTDLP_MESSAGE = "پکیج yt-dlp نصب نیست. با دستور  pip install yt-dlp  نصبش کن."

JS_RUNTIME_HINT = (
    "یوتیوب بدون JavaScript runtime فقط تصویر/تامبنیل می‌دهد و فرمت ویدیویی در دسترس نیست.\n"
    "راه‌حل: ۱) deno را نصب کن (winget install DenoLand.Deno) و برنامه را دوباره باز کن؛ "
    "۲) pip install -U \"yt-dlp[default]\""
)


class _Cancelled(Exception):
    pass


# ---------- ابزارهای کمکی ----------
def default_download_dir() -> Path:
    path = Path.home() / "Downloads"
    return path if path.exists() else Path.home()


def ytdlp_runtime_options() -> dict:
    """تنظیمات JS runtime برای yt-dlp. deno به‌صورت پیش‌فرض فعال است؛ node/bun/quickjs
    باید صریحاً فعال شوند، پس اولین runtime موجود در PATH را پیدا و معرفی می‌کنیم."""
    for name in ("deno", "node", "bun", "quickjs"):
        path = shutil.which(name)
        if path:
            return {"js_runtimes": {name: {"path": path}}}
    return {}


def clean_error(exc) -> str:
    text = _ANSI.sub("", str(exc)).strip()
    text = re.sub(r"^ERROR:\s*", "", text)
    text = text or "خطای ناشناخته"
    if "Requested format is not available" in text and "youtube" in text.lower():
        text += "\n\n" + JS_RUNTIME_HINT
    return text


def _fetch(url: str, timeout: int = 15, headers: dict | None = None) -> bytes:
    request_headers = {"User-Agent": USER_AGENT}
    for key, value in (headers or {}).items():
        # urllib فشرده‌سازی را باز نمی‌کند؛ پس Accept-Encoding نباید فرستاده شود
        if key.lower() != "accept-encoding":
            request_headers[key] = value
    request = urllib.request.Request(url, headers=request_headers)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def _url_ext(url: str) -> str:
    return Path(urllib.parse.urlparse(url).path).suffix.lstrip(".").lower()


def _sniff_ext(data: bytes, fallback: str = "jpg") -> str:
    """پسوند واقعی تصویر را از روی محتوا تشخیص می‌دهد."""
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    return fallback


def _thumbnail_candidates(info: dict) -> list[str]:
    """آدرس تامبنیل‌ها از بهترین به بدترین؛ jpg ها اولویت دارند (سازگارتر با Qt)."""
    thumbs = [t["url"] for t in (info.get("thumbnails") or []) if t.get("url")]
    jpgs = [u for u in thumbs if ".jpg" in u.split("?")[0].lower()]
    candidates = list(reversed(jpgs))
    if info.get("thumbnail"):
        candidates.append(info["thumbnail"])
    seen, ordered = set(), []
    for url in candidates:
        if url not in seen:
            seen.add(url)
            ordered.append(url)
    return ordered


def _fetch_best_thumbnail(info: dict) -> tuple[str, bytes]:
    for url in _thumbnail_candidates(info)[:4]:
        try:
            data = _fetch(url)
            if data:
                return url, data
        except Exception:
            continue
    return "", b""


def _safe_name(title: str, fallback: str) -> str:
    name = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", title or "").strip(" .")[:120]
    return name or fallback or "video"


def _unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    for i in range(1, 1000):
        candidate = path.with_name(f"{path.stem} ({i}){path.suffix}")
        if not candidate.exists():
            return candidate
    return path


def _fmt_speed(bps: float) -> str:
    units = ["B/s", "KB/s", "MB/s", "GB/s"]
    i = 0
    while bps >= 1024 and i < len(units) - 1:
        bps /= 1024
        i += 1
    return f"{bps:.1f} {units[i]}"


def _first_entry(info: dict) -> dict:
    if info.get("_type") == "playlist" and info.get("entries"):
        return next(iter(info["entries"]))
    return info


def _result_path(ydl, info: dict) -> Path:
    info = _first_entry(info)
    downloads = info.get("requested_downloads") or []
    path = downloads[0].get("filepath") if downloads else None
    return Path(path or ydl.prepare_filename(info))


# ---------- تشخیص عکس / ویدیو ----------
def _is_video_format(fmt: dict) -> bool:
    return fmt.get("vcodec") not in (None, "none")


def _format_bytes(fmt: dict, duration: float) -> int:
    """حجم یک فرمت: اگر سرور اعلام کرده همان، وگرنه تخمین از بیت‌ریت × مدت."""
    exact = fmt.get("filesize") or fmt.get("filesize_approx")
    if exact:
        return int(exact)
    rate = fmt.get("tbr") or ((fmt.get("vbr") or 0) + (fmt.get("abr") or 0))
    return int(rate * 1000 / 8 * duration) if rate and duration else 0


def _estimate_sizes(entry: dict) -> tuple[dict[int, int], dict[int, int], int]:
    """حجم تقریبی هر کیفیت: (فقط‌تصویر، تصویر+صدا، فقط‌صدا) به‌ازای هر ارتفاع."""
    duration = entry.get("duration") or 0
    formats = entry.get("formats") or []
    audio_only = [f for f in formats if f.get("acodec") not in (None, "none") and not _is_video_format(f)]
    audio_size = 0
    if audio_only:
        best = max(audio_only, key=lambda f: f.get("abr") or f.get("tbr") or 0)
        audio_size = _format_bytes(best, duration)

    video_only: dict[int, int] = {}
    with_av: dict[int, int] = {}
    for f in formats:
        height = f.get("height")
        if not height or not _is_video_format(f):
            continue
        size = _format_bytes(f, duration)
        if not size:
            continue
        has_audio = f.get("acodec") not in (None, "none")
        if has_audio:
            with_av[height] = max(with_av.get(height, 0), size)
        else:
            video_only[height] = max(video_only.get(height, 0), size)

    video = {h: v for h, v in video_only.items()}
    video.update({h: v for h, v in with_av.items() if h not in video})
    both = {h: v + audio_size for h, v in video_only.items()}
    both.update({h: v for h, v in with_av.items() if h not in both})
    return video, both, audio_size


def _entry_is_image(entry: dict) -> bool:
    """مورد فقط وقتی عکس است که هیچ فرمت ویدیویی نداشته باشد و پسوندش تصویری باشد."""
    formats = entry.get("formats") or []
    if any(_is_video_format(f) for f in formats):
        return False
    if (entry.get("ext") or "").lower() in IMAGE_EXTS:
        return True
    return bool(formats) and all((f.get("ext") or "").lower() in IMAGE_EXTS for f in formats)


def _entry_image_url(entry: dict) -> str:
    if entry.get("url") and (entry.get("ext") or "").lower() in IMAGE_EXTS:
        return entry["url"]
    for fmt in reversed(entry.get("formats") or []):  # yt-dlp فرمت‌ها را از بد به خوب می‌چیند
        if (fmt.get("ext") or "").lower() in IMAGE_EXTS and fmt.get("url"):
            return fmt["url"]
    return entry.get("url") or ""


def _image_size(data: bytes) -> tuple[int, int]:
    image = QImage.fromData(data)
    return (image.width(), image.height()) if not image.isNull() else (0, 0)


def _new_item(index: int, entry: dict) -> dict:
    return {
        "index": index,
        "kind": "video",
        "id": entry.get("id") or "",
        "title": entry.get("title") or "",
        "duration": entry.get("duration") or 0,
        "heights": [],
        "width": 0,
        "height": 0,
        "ext": (entry.get("ext") or "").lower(),
        "size": 0,
        "sizes_video": {},   # ارتفاع → حجم تقریبی (فقط تصویر)
        "sizes_av": {},      # ارتفاع → حجم تقریبی (تصویر + صدا)
        "audio_size": 0,
        "webpage_url": entry.get("webpage_url") or entry.get("original_url") or "",
        "headers": dict(entry.get("http_headers") or {}),
        "image_url": "",
        "image_bytes": b"",
        "thumbnail": "",
        "thumb_bytes": b"",
    }


def _build_item(index: int, entry: dict) -> dict:
    item = _new_item(index, entry)

    if _entry_is_image(entry):
        item["kind"] = "image"
        item["image_url"] = _entry_image_url(entry)
        data = b""
        try:
            data = _fetch(item["image_url"], headers=item["headers"])
        except Exception:
            pass
        if data:
            item["image_bytes"] = item["thumb_bytes"] = data
            item["ext"] = _sniff_ext(data, item["ext"] or _url_ext(item["image_url"]) or "jpg")
            item["size"] = len(data)
            item["width"], item["height"] = _image_size(data)
        else:  # دانلود خود عکس نشد؛ دست‌کم تامبنیل را نشان بده
            item["thumbnail"], item["thumb_bytes"] = _fetch_best_thumbnail(entry)
        return item

    item["heights"] = sorted(
        {
            f["height"]
            for f in entry.get("formats") or []
            if f.get("height") and _is_video_format(f)
        },
        reverse=True,
    )
    item["sizes_video"], item["sizes_av"], item["audio_size"] = _estimate_sizes(entry)
    item["thumbnail"], item["thumb_bytes"] = _fetch_best_thumbnail(entry)
    return item


def _collect_entries(info: dict) -> list[dict]:
    if info.get("_type") != "playlist":
        return [info]
    entries = []
    for entry in info.get("entries") or []:
        if entry:
            entries.append(entry)
        if len(entries) >= MAX_ITEMS:
            break
    return entries


def _direct_image_info(url: str) -> dict | None:
    """لینک مستقیم عکس (…jpg / png / webp): بدون yt-dlp و مستقیم دانلود می‌شود."""
    if _url_ext(url) not in IMAGE_EXTS:
        return None
    try:
        data = _fetch(url)
    except Exception:
        return None
    if not data or _image_size(data) == (0, 0):
        return None
    item = _new_item(0, {"id": Path(urllib.parse.urlparse(url).path).stem, "title": ""})
    item.update(kind="image", image_url=url, image_bytes=data, thumb_bytes=data,
                ext=_sniff_ext(data, _url_ext(url)), size=len(data))
    item["width"], item["height"] = _image_size(data)
    item["title"] = Path(urllib.parse.urlparse(url).path).stem
    return _pack_info(url, [item], [], item["title"], "")


def _pack_info(url: str, items: list[dict], raw: list[dict], title: str, uploader: str) -> dict:
    kinds = {item["kind"] for item in items}
    kind = kinds.pop() if len(kinds) == 1 else "mixed"
    first = items[0]
    return {
        "url": url,
        "id": first["id"],
        "title": title or first["title"],
        "uploader": uploader,
        "kind": kind,                      # video | image | mixed
        "items": items,
        "raw": raw if len(items) > 1 else [],
        # سازگاری با کد قدیمی: مشخصات اولین مورد
        "duration": first["duration"],
        "thumbnail": first["thumbnail"],
        "thumb_bytes": first["thumb_bytes"],
        "heights": first["heights"],
    }


# ---------- دریافت اطلاعات ----------
class InfoWorker(QThread):
    """اطلاعات ویدیو/عکس (و همه‌ی موردهای یک پست چندتایی) را می‌گیرد، بدون دانلود."""

    done = Signal(object)
    failed = Signal(str)

    def __init__(self, url: str, parent=None):
        super().__init__(parent)
        self.url = url

    def run(self):
        direct = _direct_image_info(self.url)
        if direct is not None:
            self.done.emit(direct)
            return

        try:
            import yt_dlp
        except ImportError:
            self.failed.emit(MISSING_YTDLP_MESSAGE)
            return

        options = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "noplaylist": True,
            "playlistend": MAX_ITEMS,
            "socket_timeout": 20,
            **ytdlp_runtime_options(),
        }
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                info = ydl.extract_info(self.url, download=False)

            entries = _collect_entries(info)
            if not entries:
                raise RuntimeError("هیچ ویدیو یا عکسی در این لینک پیدا نشد.")
            items = [_build_item(i, entry) for i, entry in enumerate(entries)]
            uploader = info.get("uploader") or info.get("channel") or (
                entries[0].get("uploader") or entries[0].get("channel") or ""
            )
            self.done.emit(_pack_info(self.url, items, entries, info.get("title") or "", uploader))
        except Exception as exc:
            self.failed.emit(clean_error(exc))


# ---------- دانلود ----------
class DownloadWorker(QThread):
    """mode یکی از: av (صدا و تصویر)، audio، video (فقط تصویر)، thumb

    اگر info شامل عکس یا چند مورد باشد، موردهای انتخاب‌شده (selected) یکی‌یکی ذخیره می‌شوند:
    عکس‌ها با فرمت image_format و ویدیوها با بهترین کیفیت."""

    progress = Signal(int)
    status = Signal(str)
    done = Signal(str)      # مسیر فایل (یا پوشه، اگر چند فایل ذخیره شده باشد)
    failed = Signal(str)

    def __init__(self, url: str, mode: str, quality: int | None,
                 out_dir: Path, info: dict, selected: list[int] | None = None,
                 image_format: str = "original", parent=None):
        super().__init__(parent)
        self.url = url
        self.mode = mode
        self.quality = quality  # ارتفاع ویدیو (مثلاً 720) یا None برای بهترین
        self.out_dir = Path(out_dir)
        self.info = info
        self.selected = selected
        self.image_format = image_format if image_format in IMAGE_FORMATS else "original"
        self.saved_paths: list[Path] = []
        self._cancelled = False
        self._streams = 1
        self._finished_streams = 0
        self._base = 0.0   # سهم این مورد از پیشرفت کل (برای دانلود چندتایی)
        self._span = 1.0

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            self.out_dir.mkdir(parents=True, exist_ok=True)
            self.status.emit("در حال شروع دانلود...")
            items = self.info.get("items") or []
            if self.mode == "thumb":
                paths = [self._save_thumbnail()]
            elif len(items) > 1 or any(item["kind"] == "image" for item in items):
                paths = self._download_items(items)
            else:
                paths = [self._download_media()]
            self.saved_paths = paths
            self.progress.emit(100)
            self.done.emit(str(paths[0] if len(paths) == 1 else self.out_dir))
        except Exception as exc:
            if self._cancelled:
                return
            self.failed.emit(clean_error(exc))

    # --- پیشرفت ---
    def _emit_progress(self, fraction: float):
        self.progress.emit(min(99, int((self._base + fraction * self._span) * 100)))

    # --- تامبنیل ---
    def _save_thumbnail(self) -> Path:
        data = self.info.get("thumb_bytes") or b""
        if not data and self.info.get("thumbnail"):
            data = _fetch(self.info["thumbnail"])
        if not data:
            raise RuntimeError("تامبنیلی برای این ویدیو پیدا نشد.")

        name = _safe_name(self.info.get("title", ""), self.info.get("id", ""))
        image = QImage.fromData(data)
        if not image.isNull():
            path = _unique_path(self.out_dir / f"{name}.jpg")
            if self._write_image(image, path, "jpg"):
                return path
        path = _unique_path(self.out_dir / f"{name}.img")
        path.write_bytes(data)
        return path

    # --- عکس‌ها و پست‌های چندتایی ---
    @staticmethod
    def _write_image(image: QImage, path: Path, fmt: str) -> bool:
        if fmt == "jpg" and image.hasAlphaChannel():  # JPG شفافیت ندارد؛ روی سفید بنشان
            flat = QImage(image.size(), QImage.Format_RGB32)
            flat.fill(Qt.white)
            painter = QPainter(flat)
            painter.drawImage(0, 0, image)
            painter.end()
            image = flat
        qt_format = {"jpg": "JPG", "png": "PNG", "webp": "WEBP"}[fmt]
        return image.save(str(path), qt_format, 95)

    def _save_image(self, item: dict, number: int) -> Path:
        data = item.get("image_bytes") or b""
        if not data and item.get("image_url"):
            data = _fetch(item["image_url"], headers=item.get("headers"))
        if not data:
            raise RuntimeError("دانلود عکس انجام نشد.")

        base = _safe_name(item.get("title") or self.info.get("title", ""), item.get("id") or "image")
        if number:
            base = f"{base} ({number})"

        if self.image_format != "original":
            image = QImage.fromData(data)
            if not image.isNull():
                path = _unique_path(self.out_dir / f"{base}.{self.image_format}")
                if self._write_image(image, path, self.image_format):
                    return path
        ext = item.get("ext") or _sniff_ext(data)
        path = _unique_path(self.out_dir / f"{base}.{ext}")
        path.write_bytes(data)
        return path

    def _download_items(self, items: list[dict]) -> list[Path]:
        indexes = self.selected if self.selected is not None else range(len(items))
        chosen = [items[i] for i in indexes if 0 <= i < len(items)]
        if not chosen:
            raise RuntimeError("هیچ موردی برای دانلود انتخاب نشده است.")

        total = len(chosen)
        self._span = 1 / total
        paths = []
        for position, item in enumerate(chosen):
            if self._cancelled:
                raise _Cancelled()
            self._base = position / total
            self.status.emit(f"در حال دانلود {position + 1} از {total}..." if total > 1
                             else "در حال دانلود...")
            if item["kind"] == "image":
                paths.append(self._save_image(item, position + 1 if total > 1 else 0))
            else:
                paths.append(self._download_gallery_video(item))
            self._emit_progress(1.0)
        return paths

    def _download_gallery_video(self, item: dict) -> Path:
        import yt_dlp

        self._streams, self._finished_streams = 1, 0
        raw_entries = self.info.get("raw") or []
        raw = raw_entries[item["index"]] if item["index"] < len(raw_entries) else None

        with yt_dlp.YoutubeDL(self._ydl_options("av")) as ydl:
            if raw is not None:
                result = ydl.process_ie_result(copy.deepcopy(raw), download=True)
            else:
                result = ydl.extract_info(item.get("webpage_url") or self.url, download=True)
            return _result_path(ydl, result)

    # --- ویدیو / صدا ---
    def _hook(self, d: dict):
        if self._cancelled:
            raise _Cancelled()
        state = d.get("status")
        if state == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            if total:
                percent = d.get("downloaded_bytes", 0) / total
                self._emit_progress((self._finished_streams + percent) / self._streams)
            text = "در حال دانلود"
            if d.get("speed"):
                text += f"  ·  \u2066{_fmt_speed(d['speed'])}\u2069"
            self.status.emit(text)
        elif state == "finished":
            self._finished_streams += 1
            self.status.emit("در حال پردازش...")

    def _ydl_options(self, mode: str) -> dict:
        has_ffmpeg = shutil.which("ffmpeg") is not None
        cap = f"[height<={self.quality}]" if self.quality else ""

        # کیفیت واقعیِ دانلودشده در اسم فایل می‌آید تا کیفیت‌های مختلف روی هم نیفتند
        # و yt-dlp فایل قبلی را به‌عنوان «قبلاً دانلود شده» رد نکند.
        if mode in ("av", "video"):
            filename = "%(title).120s [%(id)s] [%(height)sp].%(ext)s"
        else:
            filename = "%(title).120s [%(id)s].%(ext)s"

        options = {
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "noplaylist": True,
            "socket_timeout": 20,
            "windowsfilenames": True,
            "outtmpl": str(self.out_dir / filename),
            "progress_hooks": [self._hook],
            **ytdlp_runtime_options(),
        }

        if mode == "av":
            if has_ffmpeg:
                options["format"] = f"bv*{cap}+ba/b{cap}/b"
                options["merge_output_format"] = "mp4"
                self._streams = 2
            else:
                # بدون ffmpeg امکان ادغام صدا و تصویر نیست؛ فرمت تک‌فایلی انتخاب می‌شود
                options["format"] = f"b{cap}/b"
        elif mode == "video":
            options["format"] = f"bv{cap}/bv*{cap}/bv"
        else:  # audio
            options["format"] = "ba/b"
            if has_ffmpeg:
                options["postprocessors"] = [
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": "192",
                    }
                ]
        return options

    def _download_media(self) -> Path:
        try:
            import yt_dlp
        except ImportError:
            raise RuntimeError(MISSING_YTDLP_MESSAGE)

        self._streams, self._finished_streams = 1, 0
        with yt_dlp.YoutubeDL(self._ydl_options(self.mode)) as ydl:
            return _result_path(ydl, ydl.extract_info(self.url, download=True))