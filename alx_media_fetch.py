import json
import os
import re
import subprocess
import sys
import tempfile
import traceback
import urllib.request
import zipfile
from collections import deque

from PySide6.QtCore import QSettings, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPalette, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

FROZEN = bool(getattr(sys, "frozen", False))

if FROZEN:
    BASE_DIR = os.path.dirname(sys.executable)
    RESOURCE_DIR = getattr(sys, "_MEIPASS", BASE_DIR)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    RESOURCE_DIR = BASE_DIR
    try:
        import static_ffmpeg
        static_ffmpeg.add_paths()
    except ImportError:
        pass

APP_NAME = "ALX Media Fetch"
APP_VERSION = "2.0.0"
DEV_CREDIT = "Developed by Eng. Yousef Samir"
ICON_NAME = "assets/icon.ico"
LOGO_PNG_NAME = "assets/icon.png"

TOOLS_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA") or BASE_DIR, "ALXMediaTools"
)
YT_DLP_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"
FFMPEG_ZIP_URL = "https://github.com/zackees/ffmpeg_bins/raw/main/v8.0/win32.zip"
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

# Default quality presets (supports up to 4K + multiple audio formats)
QUALITY_PRESETS = [
    ("4K (2160p)", "bv*[height<=2160]+ba/b[height<=2160]/b"),
    ("2K (1440p)", "bv*[height<=1440]+ba/b[height<=1440]/b"),
    ("1080p (Full HD)", "bv*[vcodec^=avc1][height<=1080]+ba/bv*[height<=1080]+ba/b[height<=1080]/b"),
    ("720p (HD)", "bv*[vcodec^=avc1][height<=720]+ba/bv*[height<=720]+ba/b[height<=720]/b"),
    ("480p (أخف)", "bv*[vcodec^=avc1][height<=480]+ba/bv*[height<=480]+ba/b[height<=480]/b"),
    ("360p", "bv*[vcodec^=avc1][height<=360]+ba/bv*[height<=360]+ba/b[height<=360]/b"),
    ("صوت فقط MP3", "audio:mp3"),
    ("صوت فقط M4A", "audio:m4a"),
    ("صوت فقط WAV", "audio:wav"),
]
PRESET_MAP = dict(QUALITY_PRESETS)

STATUS_BADGES = {
    "loading": ("⏳ جاري جلب البيانات…", "#8f8fa3"),
    "ready": ("جاهز للتحميل", "#58a6ff"),
    "waiting": ("⏳ في الانتظار", "#d29922"),
    "downloading": ("⬇️ جاري التحميل…", "#4f8cff"),
    "done": ("✅ تم التحميل", "#3fb950"),
    "failed": ("❌ فشل التحميل", "#ff6b6b"),
    "stopped": ("⏹ متوقف", "#f0883e"),
}

PROG_RE = re.compile(
    r"\[download\]\s+([\d.]+)%\s+of\s+~?\s*([\d.]+)(KiB|MiB|GiB)"
    r"(?:\s+at\s+([\d.]+)(KiB|MiB)/s)?"
)
DEST_RE = re.compile(r"\[download\] Destination:\s+(.+)")
MERGE_RE = re.compile(r'\[Merger\] Merging formats into\s+"(.+)"')
AUDIO_RE = re.compile(r"\[ExtractAudio\] Destination:\s+(.+)")
PL_RE = re.compile(r"\[download\] Downloading (?:item|video) (\d+) of (\d+)")
TIME_RE = re.compile(r"^(?:(\d{1,2}):)?(\d{1,2}):(\d{2})$")


def log(msg):
    if sys.stdout is not None:
        try:
            print(msg, flush=True)
        except Exception:
            pass


def _excepthook(etype, value, tb):
    msg = "".join(traceback.format_exception(etype, value, tb))
    log(msg)
    try:
        QMessageBox.critical(
            None,
            "خطأ غير متوقع",
            "حصل خطأ غير متوقع أثناء التشغيل. حاول إعادة المحاولة أو أعد فتح البرنامج.",
        )
    except Exception:
        pass


sys.excepthook = _excepthook


def human_size(num_bytes):
    if not num_bytes or num_bytes <= 0:
        return ""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return ""


def format_duration(seconds):
    if seconds is None:
        return ""
    try:
        s = int(seconds)
    except (TypeError, ValueError):
        return ""
    if s <= 0:
        return ""
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def parse_timestamp(text):
    """Validate MM:SS or HH:MM:SS timestamp. Returns (normalized_str, total_seconds) or (None, None)."""
    raw = (text or "").strip()
    if not raw:
        return None, None
    m = TIME_RE.match(raw)
    if not m:
        return None, None
    h = int(m.group(1) or 0)
    mn = int(m.group(2))
    sec = int(m.group(3))
    if mn >= 60 or sec >= 60:
        return None, None
    total = h * 3600 + mn * 60 + sec
    norm = f"{h:02d}:{mn:02d}:{sec:02d}" if h else f"{mn:02d}:{sec:02d}"
    return norm, total


def rounded_pixmap(pixmap: QPixmap, w: int, h: int, radius: int = 8) -> QPixmap:
    """Scale and crop a QPixmap to cover (w, h) with smooth rounded corners."""
    scaled = pixmap.scaled(
        w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
    )
    x = max(0, (scaled.width() - w) // 2)
    y = max(0, (scaled.height() - h) // 2)
    cropped = scaled.copy(x, y, w, h)

    out = QPixmap(w, h)
    out.fill(Qt.transparent)
    painter = QPainter(out)
    painter.setRenderHint(QPainter.Antialiasing)
    path = QPainterPath()
    path.addRoundedRect(0, 0, w, h, radius, radius)
    painter.setClipPath(path)
    painter.drawPixmap(0, 0, cropped)
    painter.end()
    return out


def _download(url, dest, cb=None):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    part = dest + ".part"

    def hook(n, bs, total):
        if cb and total > 0:
            cb(min(99, int(n * bs * 100 / total)))

    urllib.request.urlretrieve(url, part, reporthook=hook)
    os.replace(part, dest)


def ensure_exe_tools(status=None):
    """Download yt-dlp.exe and ffmpeg once on first run for standalone Windows builds."""
    cb = status or (lambda _m: None)
    os.makedirs(TOOLS_DIR, exist_ok=True)
    ytdlp = os.path.join(TOOLS_DIR, "yt-dlp.exe")
    if not os.path.exists(ytdlp):
        cb("🔧 بنزّل yt-dlp — أول مرة بس…")
        _download(YT_DLP_URL, ytdlp, lambda p: cb(f"🔧 yt-dlp… {p}%"))

    ffmpeg = os.path.join(TOOLS_DIR, "ffmpeg.exe")
    ffprobe = os.path.join(TOOLS_DIR, "ffprobe.exe")
    if not (os.path.exists(ffmpeg) and os.path.exists(ffprobe)):
        cb("🔧 بنزّل ffmpeg — أول مرة بس…")
        with tempfile.TemporaryDirectory() as td:
            zpath = os.path.join(td, "ffmpeg.zip")
            _download(FFMPEG_ZIP_URL, zpath, lambda p: cb(f"🔧 ffmpeg… {p}%"))
            with zipfile.ZipFile(zpath) as zf:
                for name in zf.namelist():
                    base = os.path.basename(name).lower()
                    if base in ("ffmpeg.exe", "ffprobe.exe"):
                        with zf.open(name) as src, open(
                            os.path.join(TOOLS_DIR, base), "wb"
                        ) as dst:
                            dst.write(src.read())
    return ytdlp


def ytdlp_base_cmd(status=None):
    if FROZEN:
        ytdlp = ensure_exe_tools(status)
        return [ytdlp]
    return [sys.executable, "-m", "yt_dlp"]


def cookie_name_for(url):
    """Matching optional local cookies file for the target site."""
    low = url.lower()
    if "instagram.com" in low:
        return "ig_cookies.txt"
    if "facebook.com" in low or "fb.watch" in low:
        return "fb_cookies.txt"
    if "tiktok.com" in low:
        return "tiktok_cookies.txt"
    if "x.com" in low or "twitter.com" in low:
        return "x_cookies.txt"
    return "yt_cookies.txt"


def build_format_options(info):
    """
    Build per-video quality dropdown options [(display_label, format_spec), ...]
    with estimated sizes computed from yt-dlp JSON formats.
    """
    formats = info.get("formats") or []
    duration = info.get("duration") or 0

    def est_bytes(f):
        sz = f.get("filesize") or f.get("filesize_approx")
        if sz:
            return int(sz)
        tbr = f.get("tbr") or f.get("vbr") or f.get("abr")
        if tbr and duration:
            return int((float(tbr) * 1000 / 8) * float(duration))
        return 0

    # Best audio size estimate for video+audio merge
    best_audio_bytes = 0
    for f in formats:
        if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none"):
            best_audio_bytes = max(best_audio_bytes, est_bytes(f))

    # Map available video heights to largest matching stream estimate
    height_sizes = {}
    for f in formats:
        h = f.get("height")
        vcodec = f.get("vcodec")
        if not h or vcodec in (None, "none"):
            continue
        for tier in (2160, 1440, 1080, 720, 480, 360):
            if h >= tier - 40 and h <= tier + 80:
                sz = est_bytes(f)
                if f.get("acodec") in (None, "none"):
                    sz += best_audio_bytes
                height_sizes[tier] = max(height_sizes.get(tier, 0), sz)
                break

    tier_defs = [
        (2160, "4K (2160p)", PRESET_MAP["4K (2160p)"]),
        (1440, "2K (1440p)", PRESET_MAP["2K (1440p)"]),
        (1080, "1080p (Full HD)", PRESET_MAP["1080p (Full HD)"]),
        (720, "720p (HD)", PRESET_MAP["720p (HD)"]),
        (480, "480p (أخف)", PRESET_MAP["480p (أخف)"]),
        (360, "360p", PRESET_MAP["360p"]),
    ]

    options = []
    if height_sizes:
        for tier, label, spec in tier_defs:
            if tier in height_sizes:
                sz_txt = human_size(height_sizes[tier])
                disp = f"{label}  ·  ~{sz_txt}" if sz_txt else label
                options.append((disp, spec))
    if not options:
        for label, spec in QUALITY_PRESETS[:6]:
            options.append((label, spec))

    # Audio options
    audio_sz = human_size(best_audio_bytes)
    for label, spec in QUALITY_PRESETS[6:]:
        disp = f"{label}  ·  ~{audio_sz}" if (audio_sz and spec != "audio:wav") else label
        options.append((disp, spec))

    return options


# ══════════════════════════════════════════════════════════════════════
# Background Workers
# ══════════════════════════════════════════════════════════════════════

class MetadataWorker(QThread):
    """Fetches video title, channel, duration, available 4K/HD resolutions, and thumbnail."""
    fetched = Signal(dict)

    def __init__(self, item_id, url, is_playlist=False):
        super().__init__()
        self.item_id = item_id
        self.url = url
        self.is_playlist = is_playlist

    def run(self):
        result = {"item_id": self.item_id, "ok": False}
        try:
            cmd = ytdlp_base_cmd() + [
                "--dump-single-json",
                "--no-warnings",
                "--skip-download",
            ]
            if self.is_playlist:
                cmd += ["--flat-playlist", "--playlist-items", "1:50"]
            else:
                cmd += ["--no-playlist"]

            ck = os.path.join(BASE_DIR, cookie_name_for(self.url))
            if os.path.exists(ck):
                cmd += ["--cookies", ck]
            cmd.append(self.url)

            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=CREATE_NO_WINDOW,
                timeout=20,
            )
            if res.returncode != 0 or not res.stdout.strip():
                self.fetched.emit(result)
                return

            info = json.loads(res.stdout)
            entries = info.get("entries")
            is_pl = bool(entries and len(entries) >= 2)
            title = info.get("title") or self.url
            channel = info.get("uploader") or info.get("channel") or ""
            duration = info.get("duration")
            thumb_url = info.get("thumbnail")

            if is_pl:
                pl_count = info.get("playlist_count") or len(entries)
                meta_line = f"🎬 قائمة تشغيل ({pl_count} فيديو)"
                if channel:
                    meta_line = f"{channel}  ·  {meta_line}"
                if not thumb_url and entries:
                    first = entries[0] or {}
                    thumb_url = first.get("thumbnail") or (
                        (first.get("thumbnails") or [{}])[-1].get("url")
                    )
                options = list(QUALITY_PRESETS)
            else:
                parts = []
                if channel:
                    parts.append(channel)
                dur_txt = format_duration(duration)
                if dur_txt:
                    parts.append(dur_txt)
                meta_line = "  ·  ".join(parts) if parts else "فيديو جاهز للتحميل"
                options = build_format_options(info)

            thumb_bytes = b""
            if thumb_url:
                try:
                    req = urllib.request.Request(
                        thumb_url, headers={"User-Agent": "Mozilla/5.0"}
                    )
                    with urllib.request.urlopen(req, timeout=8) as resp:
                        thumb_bytes = resp.read()
                except Exception:
                    thumb_bytes = b""

            result.update({
                "ok": True,
                "title": title,
                "meta_line": meta_line,
                "options": options,
                "thumb_bytes": thumb_bytes,
                "is_playlist": is_pl,
            })
        except Exception as exc:
            log(f"Metadata fetch skipped: {exc}")
        self.fetched.emit(result)


class UpdateEngineWorker(QThread):
    """Updates yt-dlp engine in-place from inside the app."""
    finished_msg = Signal(bool, str)

    def run(self):
        try:
            if FROZEN:
                ytdlp = ensure_exe_tools()
                res = subprocess.run(
                    [ytdlp, "-U"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=CREATE_NO_WINDOW,
                    timeout=90,
                )
            else:
                res = subprocess.run(
                    [sys.executable, "-m", "pip", "install", "-U", "yt-dlp"],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=CREATE_NO_WINDOW,
                    timeout=90,
                )
            output = (res.stdout or "") + "\n" + (res.stderr or "")
            log(output)
            if res.returncode == 0:
                if "up to date" in output.lower() or "already satisfied" in output.lower():
                    self.finished_msg.emit(True, "✅ محرك yt-dlp على أحدث إصدار بالفعل.")
                else:
                    self.finished_msg.emit(True, "✅ تم تحديث محرك yt-dlp بنجاح!")
            else:
                self.finished_msg.emit(
                    False, "تعذّر تحديث yt-dlp حالياً. تأكد من الاتصال بالإنترنت وحاول مرة أخرى."
                )
        except Exception as exc:
            log(f"Update error: {exc}")
            self.finished_msg.emit(
                False, "تعذّر تحديث yt-dlp حالياً. تأكد من الاتصال بالإنترنت وحاول مرة أخرى."
            )


class DownloadWorker(QThread):
    progress = Signal(int, str)
    done = Signal(str, str)
    failed = Signal(str)
    stopped = Signal(str)
    pl_progress = Signal(int, int)

    def __init__(
        self,
        url,
        format_spec,
        outdir,
        download_playlist=False,
        subtitles=False,
        clip_start=None,
        clip_end=None,
    ):
        super().__init__()
        self.url = url
        self.format_spec = format_spec
        self.outdir = outdir
        self.download_playlist = download_playlist
        self.subtitles = subtitles
        self.clip_start = clip_start
        self.clip_end = clip_end
        self._proc = None
        self._cancelled = False
        self.is_playlist = False
        self.pl_total = 0

    def cancel(self):
        self._cancelled = True
        p = self._proc
        if p is None or p.poll() is not None:
            return
        try:
            if os.name == "nt":
                subprocess.run(
                    ["taskkill", "/PID", str(p.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=CREATE_NO_WINDOW,
                    timeout=5,
                )
                if p.poll() is None:
                    p.kill()
            else:
                p.kill()
        except Exception:
            try:
                p.terminate()
            except Exception:
                pass

    def run(self):
        try:
            self._run()
        except Exception:
            log(traceback.format_exc())
            self.failed.emit("حصل خطأ غير متوقع أثناء التحميل.")

    def _run(self):
        cmd = ytdlp_base_cmd(lambda m: self.progress.emit(0, m)) + [self.url]

        playlist_flag = "--yes-playlist" if self.download_playlist else "--no-playlist"
        cmd += [
            "--newline",
            playlist_flag,
            "--retries",
            "3",
            "--windows-filenames",
            "-o",
            os.path.join(self.outdir, "%(title).80B.%(ext)s"),
        ]
        if FROZEN and os.path.exists(os.path.join(TOOLS_DIR, "ffmpeg.exe")):
            cmd += ["--ffmpeg-location", TOOLS_DIR]

        is_audio = self.format_spec.startswith("audio:")
        if is_audio:
            audio_fmt = self.format_spec.split(":", 1)[1]
            cmd += ["-f", "ba/b", "-x", "--audio-format", audio_fmt]
        else:
            cmd += ["-f", self.format_spec, "--merge-output-format", "mp4"]
            if self.subtitles:
                cmd += [
                    "--write-subs",
                    "--write-auto-subs",
                    "--sub-langs",
                    "ar.*,ar,en.*,en",
                    "--convert-subs",
                    "srt",
                    "--embed-subs",
                ]

        # Clip / Trim by timestamp
        if self.clip_start or self.clip_end:
            start_s = self.clip_start or "00:00"
            end_s = self.clip_end or "inf"
            cmd += ["--download-sections", f"*{start_s}-{end_s}", "--force-keyframes-at-cuts"]

        ck = os.path.join(BASE_DIR, cookie_name_for(self.url))
        if os.path.exists(ck):
            cmd += ["--cookies", ck]

        log("CMD> " + " ".join(cmd))

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=CREATE_NO_WINDOW,
        )
        self._proc = proc

        if self._cancelled:
            try:
                proc.kill()
            except Exception:
                pass
            proc.wait()
            self._proc = None
            self.stopped.emit(self.url)
            return

        recent = deque(maxlen=12)
        final_file, first_dest = None, None
        for line in proc.stdout:
            recent.append(line.rstrip())
            mm = MERGE_RE.search(line)
            if mm:
                final_file = mm.group(1).strip()
            am = AUDIO_RE.search(line)
            if am:
                final_file = am.group(1).strip()
            dm = DEST_RE.search(line)
            if dm and not first_dest:
                first_dest = dm.group(1).strip()
            m = PROG_RE.search(line)
            if m:
                pct = float(m.group(1))
                speed = f" — {m.group(4)}{m.group(5)}/s" if m.group(4) else ""
                self.progress.emit(
                    int(pct), f"{pct:.0f}% من {m.group(2)}{m.group(3)}{speed}"
                )
            pm = PL_RE.search(line)
            if pm:
                self.pl_total = int(pm.group(2))
                if self.pl_total >= 2:
                    self.is_playlist = True
                    self.pl_progress.emit(int(pm.group(1)) - 1, self.pl_total)

        proc.wait()
        self._proc = None

        if self._cancelled:
            self.stopped.emit(self.url)
            return

        if proc.returncode == 0:
            if self.is_playlist:
                self.pl_progress.emit(self.pl_total, self.pl_total)
                self.done.emit(
                    f"✅ خلصت القائمة كاملة — {self.pl_total} فيديو في: {self.outdir}",
                    "",
                )
                return
            shown = final_file or first_dest
            if shown:
                name = re.sub(
                    r"\.f\d+(\.[A-Za-z0-9]+)$", r"\1", os.path.basename(shown)
                )
                self.done.emit(f"✅ نزل: {name}", shown)
            else:
                self.done.emit(f"✅ خلص — الفولدر: {self.outdir}", "")
        else:
            log("\n".join(recent))
            self.failed.emit(
                "فشل التحميل — تأكد من صحة الرابط أو حدّث محرك yt-dlp من الزر العلوي."
            )


# ══════════════════════════════════════════════════════════════════════
# Rich Queue Card Widget (Thumbnail + Title + Per-Card 4K Quality + Actions)
# ══════════════════════════════════════════════════════════════════════

class QueueCardWidget(QFrame):
    download_clicked = Signal(int)
    open_clicked = Signal(int)
    copy_clicked = Signal(int)
    remove_clicked = Signal(int)

    def __init__(self, item_id, url, default_quality, tags_text=""):
        super().__init__()
        self.item_id = item_id
        self.setObjectName("queueCard")

        root = QHBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(12)

        # Thumbnail (16:9)
        self.thumb = QLabel("🎬")
        self.thumb.setObjectName("thumb")
        self.thumb.setFixedSize(128, 72)
        self.thumb.setAlignment(Qt.AlignCenter)
        root.addWidget(self.thumb)

        # Middle info column
        mid = QVBoxLayout()
        mid.setSpacing(4)

        self.title_lbl = QLabel(url)
        self.title_lbl.setObjectName("cardTitle")
        self.title_lbl.setToolTip(url)
        mid.addWidget(self.title_lbl)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        self.meta_lbl = QLabel("⏳ جاري جلب تفاصيل الفيديو والجودات المتاحة…")
        self.meta_lbl.setObjectName("cardMeta")
        self.tags_lbl = QLabel(tags_text)
        self.tags_lbl.setObjectName("cardTags")
        self.tags_lbl.setVisible(bool(tags_text))
        meta_row.addWidget(self.meta_lbl)
        meta_row.addWidget(self.tags_lbl)
        meta_row.addStretch()
        mid.addLayout(meta_row)

        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(8)

        self.quality_combo = QComboBox()
        self.quality_combo.setObjectName("cardCombo")
        self.quality_combo.setMinimumWidth(210)
        self.quality_combo.setFixedHeight(30)
        self.set_quality_options(QUALITY_PRESETS, default_quality)

        self.status_lbl = QLabel("⏳ جاري جلب البيانات…")
        self.status_lbl.setObjectName("cardStatus")

        ctrl_row.addWidget(self.quality_combo)
        ctrl_row.addWidget(self.status_lbl, 1)
        mid.addLayout(ctrl_row)

        self.card_bar = QProgressBar()
        self.card_bar.setFixedHeight(6)
        self.card_bar.setTextVisible(False)
        self.card_bar.setValue(0)
        self.card_bar.setVisible(False)
        mid.addWidget(self.card_bar)

        root.addLayout(mid, 1)

        # Right action buttons
        actions = QVBoxLayout()
        actions.setSpacing(6)
        actions.setAlignment(Qt.AlignVCenter)

        top_acts = QHBoxLayout()
        top_acts.setSpacing(5)
        self.btn_dl = QPushButton("⬇️")
        self.btn_dl.setObjectName("iconBtnPrimary")
        self.btn_dl.setFixedSize(32, 30)
        self.btn_dl.setToolTip("تحميل هذا الفيديو")
        self.btn_dl.clicked.connect(lambda: self.download_clicked.emit(self.item_id))

        self.btn_open = QPushButton("📂")
        self.btn_open.setObjectName("iconBtn")
        self.btn_open.setFixedSize(32, 30)
        self.btn_open.setToolTip("فتح مكان الملف")
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(lambda: self.open_clicked.emit(self.item_id))

        top_acts.addWidget(self.btn_dl)
        top_acts.addWidget(self.btn_open)

        bot_acts = QHBoxLayout()
        bot_acts.setSpacing(5)
        self.btn_copy = QPushButton("🔗")
        self.btn_copy.setObjectName("iconBtn")
        self.btn_copy.setFixedSize(32, 30)
        self.btn_copy.setToolTip("نسخ الرابط")
        self.btn_copy.clicked.connect(lambda: self.copy_clicked.emit(self.item_id))

        self.btn_del = QPushButton("🗑️")
        self.btn_del.setObjectName("iconBtnDanger")
        self.btn_del.setFixedSize(32, 30)
        self.btn_del.setToolTip("حذف من القائمة")
        self.btn_del.clicked.connect(lambda: self.remove_clicked.emit(self.item_id))

        bot_acts.addWidget(self.btn_copy)
        bot_acts.addWidget(self.btn_del)

        actions.addLayout(top_acts)
        actions.addLayout(bot_acts)
        root.addLayout(actions)

    def set_quality_options(self, options, preferred_label=None):
        self.quality_combo.blockSignals(True)
        self.quality_combo.clear()
        best_idx = 0
        pref_key = (preferred_label or "").split("·")[0].strip()
        for idx, (label, spec) in enumerate(options):
            self.quality_combo.addItem(label, spec)
            if pref_key and label.startswith(pref_key):
                best_idx = idx
        self.quality_combo.setCurrentIndex(best_idx)
        self.quality_combo.blockSignals(False)

    def selected_format_spec(self):
        return self.quality_combo.currentData() or PRESET_MAP["1080p (Full HD)"]

    def apply_metadata(self, title, meta_line, options, thumb_bytes, preferred_label):
        short_title = title if len(title) <= 78 else title[:75] + "…"
        self.title_lbl.setText(short_title)
        self.title_lbl.setToolTip(title)
        self.meta_lbl.setText(meta_line)
        self.set_quality_options(options, preferred_label)
        if thumb_bytes:
            pix = QPixmap()
            if pix.loadFromData(thumb_bytes):
                self.thumb.setPixmap(rounded_pixmap(pix, 128, 72, radius=8))

    def set_status(self, state, custom_text=None):
        text, color = STATUS_BADGES.get(state, (state, "#9aa0b5"))
        self.status_lbl.setText(custom_text or text)
        self.status_lbl.setStyleSheet(f"color: {color}; font-size: 12px; font-weight: 600;")
        is_dl = state == "downloading"
        self.quality_combo.setEnabled(not is_dl)
        self.btn_dl.setEnabled(state not in ("downloading", "waiting"))
        self.btn_del.setEnabled(not is_dl)
        self.card_bar.setVisible(is_dl or state == "done")
        if state == "done":
            self.card_bar.setValue(100)
            self.btn_open.setEnabled(True)
        elif state in ("stopped", "failed", "ready", "waiting"):
            self.card_bar.setValue(0)


# ══════════════════════════════════════════════════════════════════════
# Stylesheet & Theme
# ══════════════════════════════════════════════════════════════════════

STYLE = """
QFrame#card {
    background: #1c1c28; border: 1px solid #2b2b3d; border-radius: 14px;
}
QFrame#queueCard {
    background: #181824; border: 1px solid #2c2c40; border-radius: 10px;
}
QFrame#queueCard:hover {
    border: 1px solid #414160;
}
QLabel#thumb {
    background: #101018; border: 1px solid #2b2b3d; border-radius: 8px;
    font-size: 24px; color: #6f6f85;
}
QLabel#cardTitle { font-size: 13px; font-weight: 700; color: #f0f2fa; }
QLabel#cardMeta  { font-size: 11px; color: #8f96ad; }
QLabel#cardTags  {
    font-size: 11px; color: #b39dff; background: #26223d;
    border-radius: 5px; padding: 1px 6px; font-weight: 600;
}
QLabel#title    { font-size: 20px; font-weight: 700; color: #ffffff; }
QLabel#subtitle { color: #8f8fa3; }
QLabel#status   { color: #9aa0b5; }
QLabel#footer   { color: #5c5c70; font-size: 11px; }
QLabel#dev      { color: #9aa0b5; font-size: 12px; }
QLabel#pl       { color: #b39dff; font-weight: 600; }

QLineEdit {
    background: #14141d; border: 1px solid #2b2b3d; border-radius: 10px;
    padding: 9px 12px; font-size: 13px; color: #e8e8f0;
}
QLineEdit:focus { border: 1px solid #4f8cff; }

QComboBox {
    background: #14141d; border: 1px solid #2b2b3d; border-radius: 8px;
    padding: 6px 10px; color: #e8e8f0; font-size: 12px;
}
QComboBox:hover { border: 1px solid #3d3d55; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView {
    background: #1c1c28; color: #e8e8f0;
    selection-background-color: #4f8cff; outline: none;
}

QListWidget {
    background: #111119; border: 1px solid #2b2b3d; border-radius: 10px;
    padding: 6px; color: #cfcfe0;
}
QListWidget::item { background: transparent; margin: 3px 0px; }
QListWidget::item:selected { background: transparent; }

QPushButton {
    background: #262636; color: #e8e8f0; border: none;
    border-radius: 9px; padding: 8px 14px; font-size: 13px;
}
QPushButton:hover    { background: #32324a; }
QPushButton:disabled { background: #1e1e2b; color: #66667a; }

QPushButton#primary {
    background: #4f8cff; color: #ffffff; font-weight: 700; padding: 9px 20px;
}
QPushButton#primary:hover    { background: #6b9dff; }
QPushButton#primary:disabled { background: #2c2c40; color: #7c7c92; }

QPushButton#successBtn {
    background: #238636; color: #ffffff; font-weight: 700; padding: 9px 18px;
}
QPushButton#successBtn:hover    { background: #2ea043; }
QPushButton#successBtn:disabled { background: #233329; color: #6f8a77; }

QPushButton#stop {
    background: #3a1e28; color: #ff8a9b; font-weight: 600; padding: 8px 16px;
}
QPushButton#stop:hover    { background: #4a2531; }
QPushButton#stop:disabled { background: #262636; color: #7c7c92; font-weight: 400; }

QPushButton#iconBtn {
    background: #262636; border-radius: 7px; padding: 0px; font-size: 14px;
}
QPushButton#iconBtn:hover { background: #36364d; }
QPushButton#iconBtnPrimary {
    background: #238636; color: #ffffff; border-radius: 7px; padding: 0px; font-size: 14px;
}
QPushButton#iconBtnPrimary:hover { background: #2ea043; }
QPushButton#iconBtnDanger {
    background: #3a1e28; color: #ff8a9b; border-radius: 7px; padding: 0px; font-size: 14px;
}
QPushButton#iconBtnDanger:hover { background: #522736; }

QCheckBox { color: #cfcfe0; spacing: 7px; font-size: 12px; }
QCheckBox::indicator {
    width: 16px; height: 16px; border-radius: 4px;
    border: 1px solid #3d3d55; background: #14141d;
}
QCheckBox::indicator:checked { background: #4f8cff; border-color: #6b9dff; }

QMenu {
    background: #1c1c28; color: #e8e8f0;
    border: 1px solid #2b2b3d; border-radius: 8px; padding: 4px;
}
QMenu::item { padding: 7px 22px; border-radius: 6px; }
QMenu::item:selected { background: #4f8cff; color: #ffffff; }

QProgressBar {
    border: none; border-radius: 7px; background: #14141d;
    height: 16px; text-align: center; color: #cfcfe0; font-size: 11px;
}
QProgressBar::chunk {
    border-radius: 7px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #4f8cff, stop:1 #3fb950);
}
"""


def apply_theme(app):
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor("#171721"))
    pal.setColor(QPalette.WindowText, QColor("#e8e8f0"))
    pal.setColor(QPalette.Base, QColor("#14141d"))
    pal.setColor(QPalette.AlternateBase, QColor("#1c1c28"))
    pal.setColor(QPalette.Text, QColor("#e8e8f0"))
    pal.setColor(QPalette.Button, QColor("#262636"))
    pal.setColor(QPalette.ButtonText, QColor("#e8e8f0"))
    pal.setColor(QPalette.Highlight, QColor("#4f8cff"))
    pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    pal.setColor(QPalette.ToolTipBase, QColor("#1c1c28"))
    pal.setColor(QPalette.ToolTipText, QColor("#e8e8f0"))
    pal.setColor(QPalette.PlaceholderText, QColor("#6f6f85"))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#7c7c92"))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor("#7c7c92"))
    app.setPalette(pal)
    app.setStyleSheet(STYLE)


# ══════════════════════════════════════════════════════════════════════
# Main Application Window
# ══════════════════════════════════════════════════════════════════════

class App(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.setMinimumSize(760, 700)
        self.worker = None
        self.update_worker = None
        self.meta_workers = {}
        self.current = None
        self.last_file = ""
        self.pl_done, self.pl_total = 0, 0
        self.queue = []
        self._next_id = 1
        self.setAcceptDrops(True)

        icon_path = os.path.join(RESOURCE_DIR, ICON_NAME)
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 14)
        root.setSpacing(10)

        # ── Header ──
        header = QHBoxLayout()
        logo = QLabel()
        logo_path = os.path.join(RESOURCE_DIR, LOGO_PNG_NAME)
        if not os.path.exists(logo_path):
            logo_path = icon_path
        if os.path.exists(logo_path):
            dpr = max(1.0, float(self.devicePixelRatioF()))
            target = int(round(56 * dpr))
            pix = QPixmap(logo_path).scaled(
                target, target, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            pix.setDevicePixelRatio(dpr)
            logo.setPixmap(pix)

        titles = QVBoxLayout()
        titles.setSpacing(2)
        t1 = QLabel(APP_NAME)
        t1.setObjectName("title")
        t2 = QLabel("4K · يوتيوب · فيسبوك · إنستجرام · تيك توك · X · +1,000 موقع")
        t2.setObjectName("subtitle")
        titles.addWidget(t1)
        titles.addWidget(t2)

        header.addWidget(logo)
        header.addSpacing(8)
        header.addLayout(titles)
        header.addStretch()

        self.update_btn = QPushButton("🔄 تحديث المحرك")
        self.update_btn.setToolTip("تحديث محرك yt-dlp لأحدث إصدار بضغطة واحدة")
        self.update_btn.setFixedHeight(34)
        self.about_btn = QPushButton("ⓘ")
        self.about_btn.setFixedSize(34, 34)
        self.about_btn.setToolTip("عن البرنامج")
        header.addWidget(self.update_btn)
        header.addWidget(self.about_btn)
        root.addLayout(header)

        # ── Main Card ──
        card = QFrame()
        card.setObjectName("card")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(16, 16, 16, 16)
        card_lay.setSpacing(10)

        # URL input row
        url_row = QHBoxLayout()
        url_row.setSpacing(8)
        self.url = QLineEdit()
        self.url.setPlaceholderText("حط اللينك واضغط Enter (أو اسحبه وارميه هنا) عشان نجيبلك الجودات لحد 4K…")
        self.url.setMinimumHeight(42)
        self.url.setClearButtonEnabled(True)
        self.paste_btn = QPushButton("📋 الصق")
        self.paste_btn.setMinimumHeight(42)
        self.add_btn = QPushButton("➕ أضف للقائمة")
        self.add_btn.setObjectName("primary")
        self.add_btn.setMinimumHeight(42)
        url_row.addWidget(self.url, 1)
        url_row.addWidget(self.paste_btn)
        url_row.addWidget(self.add_btn)
        card_lay.addLayout(url_row)

        # Default quality + Folder row
        row1 = QHBoxLayout()
        row1.setSpacing(8)
        self.quality = QComboBox()
        self.quality.addItems([label for label, _ in QUALITY_PRESETS])
        self.quality.setMinimumHeight(36)
        self.folder_btn = QPushButton("📁 مكان الحفظ")
        self.folder_btn.setMinimumHeight(36)
        row1.addWidget(QLabel("الجودة الافتراضية:"))
        row1.addWidget(self.quality, 1)
        row1.addWidget(self.folder_btn)
        card_lay.addLayout(row1)

        # Options row: Playlist + Subtitles + Clip/Trim
        opts_row = QHBoxLayout()
        opts_row.setSpacing(12)
        self.playlist_chk = QCheckBox("🎬 قائمة كاملة (Playlist)")
        self.playlist_chk.setToolTip("تفعيل تحميل قائمة التشغيل بالكامل بدلاً من فيديو واحد")
        self.subs_chk = QCheckBox("💬 ترجمة (عربي / إنجليزي)")
        self.subs_chk.setToolTip("تنزيل ودمج الترجمة العربية والإنجليزية تلقائياً مع الفيديو")

        self.trim_start = QLineEdit()
        self.trim_start.setPlaceholderText("من 00:00")
        self.trim_start.setFixedWidth(92)
        self.trim_start.setFixedHeight(32)
        self.trim_start.setToolTip("بداية المقطع اختياري (مثال: 01:20 أو 01:05:00)")

        self.trim_end = QLineEdit()
        self.trim_end.setPlaceholderText("إلى 00:00")
        self.trim_end.setFixedWidth(92)
        self.trim_end.setFixedHeight(32)
        self.trim_end.setToolTip("نهاية المقطع اختياري (مثال: 03:45)")

        opts_row.addWidget(self.playlist_chk)
        opts_row.addWidget(self.subs_chk)
        opts_row.addStretch()
        opts_row.addWidget(QLabel("✂️ قص:"))
        opts_row.addWidget(self.trim_start)
        opts_row.addWidget(QLabel("–"))
        opts_row.addWidget(self.trim_end)
        card_lay.addLayout(opts_row)

        # Rich Queue List
        self.queue_list = QListWidget()
        self.queue_list.setMinimumHeight(210)
        self.queue_list.setSpacing(4)
        self.queue_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.queue_list.customContextMenuRequested.connect(self.show_queue_menu)
        card_lay.addWidget(self.queue_list, 1)

        # Queue action bar
        qbtns = QHBoxLayout()
        qbtns.setSpacing(8)
        self.dl_all_btn = QPushButton("⬇️ تحميل الكل")
        self.dl_all_btn.setObjectName("successBtn")
        self.dl_all_btn.setEnabled(False)
        self.clear_btn = QPushButton("🧹 تنظيف المنتهي")
        self.clear_all_btn = QPushButton("🗑️ مسح القائمة")
        qbtns.addWidget(self.dl_all_btn)
        qbtns.addWidget(self.clear_btn)
        qbtns.addWidget(self.clear_all_btn)
        qbtns.addStretch()
        self.folder_lbl = QLabel()
        self.folder_lbl.setObjectName("status")
        qbtns.addWidget(self.folder_lbl)
        card_lay.addLayout(qbtns)

        # Global Progress bar + Stop
        bar_row = QHBoxLayout()
        bar_row.setSpacing(8)
        self.bar = QProgressBar()
        self.bar.setTextVisible(True)
        self.stop_btn = QPushButton("⏹ إيقاف")
        self.stop_btn.setObjectName("stop")
        self.stop_btn.setMinimumHeight(34)
        self.stop_btn.setEnabled(False)
        bar_row.addWidget(self.bar, 1)
        bar_row.addWidget(self.stop_btn)
        card_lay.addLayout(bar_row)

        self.pl_label = QLabel()
        self.pl_label.setObjectName("pl")
        self.pl_label.setVisible(False)
        card_lay.addWidget(self.pl_label)

        self.status = QLabel("جاهز — حط لينك عشان نجيبلك الجودات والـ Thumbnail فوراً 🙂")
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        card_lay.addWidget(self.status)

        row2 = QHBoxLayout()
        self.open_file_btn = QPushButton("📂 افتح آخر ملف")
        self.open_file_btn.setMinimumHeight(40)
        self.open_file_btn.setEnabled(False)
        self.open_btn = QPushButton("📁 افتح الفولدر")
        self.open_btn.setMinimumHeight(40)
        row2.addWidget(self.open_file_btn, 1)
        row2.addWidget(self.open_btn)
        card_lay.addLayout(row2)

        root.addWidget(card, 1)

        footer = QLabel(f"Open Source (MIT) · Powered by yt-dlp · PySide6 · v{APP_VERSION}")
        footer.setObjectName("footer")
        footer.setAlignment(Qt.AlignCenter)
        root.addWidget(footer)

        dev = QLabel(DEV_CREDIT)
        dev.setObjectName("dev")
        dev.setAlignment(Qt.AlignCenter)
        root.addWidget(dev)

        # Load saved settings
        self.settings = QSettings("ALX", "MediaFetch")
        self.outdir = os.path.join(os.path.expanduser("~"), "Downloads")
        saved_dir = str(self.settings.value("outdir", "") or "")
        if saved_dir and os.path.isdir(saved_dir):
            self.outdir = saved_dir
        self._update_folder_label()

        saved_q = str(self.settings.value("quality", "1080p (Full HD)") or "1080p (Full HD)")
        idx = self.quality.findText(saved_q)
        if idx >= 0:
            self.quality.setCurrentIndex(idx)
        self.subs_chk.setChecked(self.settings.value("subtitles", False, type=bool))

        # Signals
        self.update_btn.clicked.connect(self.update_engine)
        self.about_btn.clicked.connect(self.show_about)
        self.paste_btn.clicked.connect(self.paste_clipboard)
        self.add_btn.clicked.connect(self.add_to_queue)
        self.url.returnPressed.connect(self.add_to_queue)
        self.folder_btn.clicked.connect(self.pick_folder)
        self.open_btn.clicked.connect(self.open_folder)
        self.open_file_btn.clicked.connect(self.open_file)
        self.dl_all_btn.clicked.connect(self.download_all)
        self.stop_btn.clicked.connect(self.stop_current)
        self.clear_btn.clicked.connect(self.clear_finished)
        self.clear_all_btn.clicked.connect(self.clear_all)
        self.quality.currentTextChanged.connect(
            lambda v: self.settings.setValue("quality", v)
        )
        self.subs_chk.toggled.connect(
            lambda v: self.settings.setValue("subtitles", v)
        )
        self.url.setFocus()

    def _update_folder_label(self):
        short = self.outdir if len(self.outdir) <= 38 else "…" + self.outdir[-36:]
        self.folder_lbl.setText(f"💾 {short}")
        self.folder_lbl.setToolTip(self.outdir)

    def _by_id(self, item_id):
        return next((d for d in self.queue if d["id"] == item_id), None)

    def _refresh_dl_all_btn(self):
        has_ready = any(
            d["status"] in ("ready", "loading", "stopped", "failed") for d in self.queue
        )
        self.dl_all_btn.setEnabled(has_ready)

    # ══════════ Queue & Metadata ══════════

    def add_to_queue(self, url=None):
        url = (url or self.url.text()).strip()
        if not url:
            QMessageBox.warning(self, "لحظة", "حط اللينك الأول 🙂")
            return
        if "://" not in url:
            url = "https://" + url

        # Validate optional clip timestamps
        raw_s = self.trim_start.text().strip()
        raw_e = self.trim_end.text().strip()
        clip_s, sec_s = parse_timestamp(raw_s)
        clip_e, sec_e = parse_timestamp(raw_e)
        if raw_s and clip_s is None:
            QMessageBox.warning(self, "تنسيق الوقت", "اكتب وقت البداية بصيغة MM:SS أو HH:MM:SS (مثال: 01:20)")
            return
        if raw_e and clip_e is None:
            QMessageBox.warning(self, "تنسيق الوقت", "اكتب وقت النهاية بصيغة MM:SS أو HH:MM:SS (مثال: 03:45)")
            return
        if sec_s is not None and sec_e is not None and sec_e <= sec_s:
            QMessageBox.warning(self, "تنسيق الوقت", "وقت النهاية لازم يكون أكبر من وقت البداية.")
            return

        tags = []
        if self.playlist_chk.isChecked():
            tags.append("🎬 Playlist")
        if self.subs_chk.isChecked():
            tags.append("💬 Subtitles")
        if clip_s or clip_e:
            tags.append(f"✂️ {clip_s or '00:00'}–{clip_e or 'النهاية'}")
        tags_text = "  ".join(tags)

        item_id = self._next_id
        self._next_id += 1
        default_q = self.quality.currentText()

        card = QueueCardWidget(item_id, url, default_q, tags_text=tags_text)
        card.download_clicked.connect(self.queue_single_item)
        card.open_clicked.connect(self.open_card_file)
        card.copy_clicked.connect(self.copy_card_link)
        card.remove_clicked.connect(self.remove_card)

        list_item = QListWidgetItem(self.queue_list)
        list_item.setSizeHint(QSize(0, 118))
        self.queue_list.addItem(list_item)
        self.queue_list.setItemWidget(list_item, card)

        entry = {
            "id": item_id,
            "url": url,
            "default_q": default_q,
            "playlist": self.playlist_chk.isChecked(),
            "subtitles": self.subs_chk.isChecked(),
            "clip_start": clip_s,
            "clip_end": clip_e,
            "status": "loading",
            "path": "",
            "item": list_item,
            "card": card,
        }
        self.queue.append(entry)

        self.url.clear()
        self.trim_start.clear()
        self.trim_end.clear()
        self.url.setFocus()
        self._refresh_dl_all_btn()
        self.status.setText("⏳ جاري جلب تفاصيل الفيديو والجودات المتاحة…")

        mw = MetadataWorker(item_id, url, is_playlist=entry["playlist"])
        mw.fetched.connect(self.on_metadata_fetched)
        mw.finished.connect(lambda iid=item_id: self.meta_workers.pop(iid, None))
        self.meta_workers[item_id] = mw
        mw.start()

    def on_metadata_fetched(self, data):
        d = self._by_id(data["item_id"])
        if not d:
            return
        card = d["card"]
        if data.get("ok"):
            card.apply_metadata(
                data["title"],
                data["meta_line"],
                data["options"],
                data.get("thumb_bytes", b""),
                d["default_q"],
            )
            if d["status"] == "loading":
                d["status"] = "ready"
                card.set_status("ready")
            self.status.setText(f"✅ جاهز: {data['title'][:70]} — اختار الجودة واضغط تحميل")
        else:
            card.meta_lbl.setText("تعذّر جلب المعاينة — يمكنك التحميل مباشرة بالجودة المختارة")
            if d["status"] == "loading":
                d["status"] = "ready"
                card.set_status("ready")
        self._refresh_dl_all_btn()

    def queue_single_item(self, item_id):
        d = self._by_id(item_id)
        if not d or d["status"] == "downloading":
            return
        d["status"] = "waiting"
        d["card"].set_status("waiting")
        self._refresh_dl_all_btn()
        self.process_next()

    def download_all(self):
        queued_any = False
        for d in self.queue:
            if d["status"] in ("ready", "loading", "stopped", "failed"):
                d["status"] = "waiting"
                d["card"].set_status("waiting")
                queued_any = True
        if queued_any:
            self._refresh_dl_all_btn()
            self.process_next()

    def process_next(self):
        if self.worker is not None and self.worker.isRunning():
            return
        for d in self.queue:
            if d["status"] == "waiting":
                d["status"] = "downloading"
                d["card"].set_status("downloading")
                self.current = d
                self.status.setStyleSheet("")
                self.bar.setValue(0)
                self.pl_done, self.pl_total = 0, 0
                self.pl_label.setVisible(False)
                self.pl_label.clear()

                fmt_spec = d["card"].selected_format_spec()
                self.worker = DownloadWorker(
                    d["url"],
                    fmt_spec,
                    self.outdir,
                    download_playlist=d["playlist"],
                    subtitles=d["subtitles"],
                    clip_start=d["clip_start"],
                    clip_end=d["clip_end"],
                )
                self.worker.progress.connect(self.on_prog)
                self.worker.done.connect(self.on_done)
                self.worker.failed.connect(self.on_fail)
                self.worker.stopped.connect(self.on_stopped)
                self.worker.pl_progress.connect(self.on_pl_progress)
                self.worker.finished.connect(self.process_next)
                self.worker.start()
                self.stop_btn.setEnabled(True)
                self._refresh_dl_all_btn()
                return

    # ══════════ Card Actions ══════════

    def copy_card_link(self, item_id):
        d = self._by_id(item_id)
        if not d:
            return
        QApplication.clipboard().setText(d["url"])
        self.status.setStyleSheet("")
        self.status.setText(f"🔗 تم نسخ الرابط: {d['url']}")

    def open_card_file(self, item_id):
        d = self._by_id(item_id)
        if not d or not d.get("path"):
            return
        self._reveal_path(d["path"])

    def remove_card(self, item_id):
        d = self._by_id(item_id)
        if not d:
            return
        if d["status"] == "downloading":
            self.status.setText("الفيديو بيتحمّل دلوقتي — وقّفه الأول قبل الحذف.")
            return
        row = self.queue_list.row(d["item"])
        if row >= 0:
            self.queue_list.takeItem(row)
        self.queue.remove(d)
        self._refresh_dl_all_btn()

    def clear_finished(self):
        for d in list(self.queue):
            if d["status"] in ("done", "failed", "stopped"):
                row = self.queue_list.row(d["item"])
                if row >= 0:
                    self.queue_list.takeItem(row)
                self.queue.remove(d)
        self._refresh_dl_all_btn()

    def clear_all(self):
        for d in list(self.queue):
            if d["status"] != "downloading":
                row = self.queue_list.row(d["item"])
                if row >= 0:
                    self.queue_list.takeItem(row)
                self.queue.remove(d)
        self._refresh_dl_all_btn()

    def show_queue_menu(self, pos):
        item = self.queue_list.itemAt(pos)
        if item is None:
            return
        d = next((x for x in self.queue if x["item"] is item), None)
        if not d:
            return
        menu = QMenu(self)
        act_dl = menu.addAction("⬇️ تحميل") if d["status"] != "downloading" else None
        act_copy = menu.addAction("🔗 نسخ الرابط")
        act_del = menu.addAction("🗑️ حذف") if d["status"] != "downloading" else None
        chosen = menu.exec(self.queue_list.viewport().mapToGlobal(pos))
        if chosen is act_copy:
            self.copy_card_link(d["id"])
        elif act_dl and chosen is act_dl:
            self.queue_single_item(d["id"])
        elif act_del and chosen is act_del:
            self.remove_card(d["id"])

    # ══════════ Worker Callbacks ══════════

    def on_prog(self, pct, txt):
        if self.pl_total >= 2:
            overall = int((self.pl_done * 100 + pct) / self.pl_total)
            val = min(100, overall)
        else:
            val = pct
        self.bar.setValue(val)
        if self.current:
            self.current["card"].card_bar.setValue(val)
            self.current["card"].set_status("downloading", f"⬇️ {txt}")
        self.status.setText(txt)

    def on_done(self, msg, path):
        if self.current:
            self.current["status"] = "done"
            self.current["path"] = path
            self.current["card"].set_status("done")
            self.current = None
        if path:
            self.last_file = path
            self.open_file_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.status.setText(msg)
        self._refresh_dl_all_btn()
        self.process_next()

    def on_fail(self, msg):
        if self.current:
            self.current["status"] = "failed"
            self.current["card"].set_status("failed")
            self.current = None
        self.stop_btn.setEnabled(False)
        self.status.setStyleSheet("color:#ff6b6b;")
        self.status.setText(msg)
        self._refresh_dl_all_btn()
        self.process_next()

    def on_stopped(self, _url):
        if self.current:
            self.current["status"] = "stopped"
            self.current["card"].set_status("stopped")
            self.current = None
        self.stop_btn.setEnabled(False)
        self.status.setStyleSheet("")
        self.bar.setValue(0)
        self.status.setText("⏹ تم الإيقاف — تقدر تضغط ⬇️ على الكارت عشان تكمل التحميل.")
        self._refresh_dl_all_btn()
        self.process_next()

    def on_pl_progress(self, done_count, total):
        self.pl_done, self.pl_total = done_count, total
        if total < 2:
            return
        self.pl_label.setText(f"🎬 قائمة التشغيل: اتحمّل {done_count} من {total} فيديو")
        self.pl_label.setVisible(True)
        if done_count >= total:
            self.bar.setValue(100)

    # ══════════ Toolbar & System Actions ══════════

    def update_engine(self):
        if self.update_worker and self.update_worker.isRunning():
            return
        self.update_btn.setEnabled(False)
        self.update_btn.setText("⏳ جاري التحديث…")
        self.status.setStyleSheet("")
        self.status.setText("🔄 جاري تحديث محرك yt-dlp لأحدث إصدار…")
        self.update_worker = UpdateEngineWorker()
        self.update_worker.finished_msg.connect(self._on_engine_updated)
        self.update_worker.start()

    def _on_engine_updated(self, ok, msg):
        self.update_btn.setEnabled(True)
        self.update_btn.setText("🔄 تحديث المحرك")
        self.status.setStyleSheet("" if ok else "color:#ff6b6b;")
        self.status.setText(msg)
        if ok:
            QMessageBox.information(self, "تحديث المحرك", msg)
        else:
            QMessageBox.warning(self, "تحديث المحرك", msg)

    def stop_current(self):
        w = self.worker
        if w is None or not w.isRunning():
            self.stop_btn.setEnabled(False)
            return
        w.cancel()
        self.status.setText("جاري إيقاف التحميل…")

    def paste_clipboard(self):
        text = QApplication.clipboard().text().strip()
        if text:
            self.url.setText(text)
            self.url.setFocus()
        else:
            self.status.setText("الحافظة فاضية 🙃")

    def pick_folder(self):
        d = QFileDialog.getExistingDirectory(self, "مكان الحفظ", self.outdir)
        if d:
            self.outdir = d
            self._update_folder_label()
            self.settings.setValue("outdir", d)

    def open_folder(self):
        if sys.platform == "win32" and hasattr(os, "startfile"):
            os.startfile(self.outdir)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", self.outdir])
        else:
            subprocess.Popen(["xdg-open", self.outdir])

    def _reveal_path(self, path):
        if not (path and os.path.exists(path)):
            QMessageBox.information(
                self, "مفيش ملف", "الملف غير موجود أو تم نقله من مكانه."
            )
            return
        if sys.platform == "win32":
            subprocess.Popen(["explorer", f"/select,{os.path.normpath(path)}"])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])

    def open_file(self):
        self._reveal_path(self.last_file)

    def show_about(self):
        QMessageBox.about(
            self,
            f"عن {APP_NAME}",
            f"<b>{APP_NAME}</b> — إصدار {APP_VERSION}<br><br>"
            "تطبيق مفتوح المصدر (MIT) لتنزيل الفيديوهات حتى 4K والصوتيات والترجمة<br>"
            "من يوتيوب وفيسبوك وإنستجرام وتيك توك وX وأكثر من 1,000 موقع.<br><br>"
            "🛠 Python · PySide6 · yt-dlp · FFmpeg<br><br>"
            f"<b>{DEV_CREDIT}</b><br>"
            '<a href="https://yousef.alxfff.com/app-store" style="color:#4f8cff;">yousef.alxfff.com/app-store</a> · '
            '<a href="https://github.com/yousefasamir71/alx-media-fetch" style="color:#4f8cff;">GitHub</a>',
        )

    def dragEnterEvent(self, event):
        md = event.mimeData()
        if (md.hasUrls() and md.urls()) or (
            md.hasText() and md.text().strip().lower().startswith("http")
        ):
            event.acceptProposedAction()

    def dropEvent(self, event):
        md = event.mimeData()
        text = ""
        if md.hasUrls():
            text = md.urls()[0].toString().strip()
        elif md.hasText():
            text = md.text().strip()
        if text.lower().startswith("http"):
            self.add_to_queue(text)

    def closeEvent(self, event):
        w = self.worker
        if w is not None and w.isRunning():
            r = QMessageBox.question(
                self,
                "لسه شغّال!",
                "في تحميل لسه شغّال — تقفل برضه؟",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if r != QMessageBox.Yes:
                event.ignore()
                return
            try:
                w.cancel()
                w.wait(3000)
                if w.isRunning():
                    w.terminate()
                    w.wait(2000)
            except Exception:
                pass
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    apply_theme(app)
    icon_path = os.path.join(RESOURCE_DIR, ICON_NAME)
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))
    w = App()
    w.show()
    sys.exit(app.exec())