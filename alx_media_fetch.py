import json
import os
import re
import shutil
import time
import subprocess
import sys
import tempfile
import traceback
import urllib.request
import zipfile
from collections import deque

from PySide6.QtCore import QSettings, QSize, Qt, QThread, QTime, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPalette, QPixmap
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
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
    QSpinBox,
    QTimeEdit,
    QToolButton,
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
APP_VERSION = "2.2.6"
DEV_CREDIT = "Developed by Eng. Yousef Samir"
ICON_NAME = "assets/icon.ico"
LOGO_PNG_NAME = "assets/icon.png"

TOOLS_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA") or BASE_DIR, "ALXMediaTools"
)
YT_DLP_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"
FFMPEG_ZIP_URL = "https://github.com/zackees/ffmpeg_bins/raw/main/v8.0/win32.zip"
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

QUALITY_PRESETS = [
    ("4K (2160p)", "bv*[height<=2160]+ba/b[height<=2160]/b"),
    ("2K (1440p)", "bv*[height<=1440]+ba/b[height<=1440]/b"),
    ("1080p (Full HD)", "bv*[vcodec^=avc1][height<=1080]+ba/bv*[height<=1080]+ba/b[height<=1080]/b"),
    ("720p (HD)", "bv*[vcodec^=avc1][height<=720]+ba/bv*[height<=720]+ba/b[height<=720]/b"),
    ("480p", "bv*[vcodec^=avc1][height<=480]+ba/bv*[height<=480]+ba/b[height<=480]/b"),
    ("360p", "bv*[vcodec^=avc1][height<=360]+ba/bv*[height<=360]+ba/b[height<=360]/b"),
    ("Audio MP3", "audio:mp3"),
    ("Audio M4A", "audio:m4a"),
    ("Audio WAV", "audio:wav"),
]
PRESET_MAP = dict(QUALITY_PRESETS)

BROWSER_OPTIONS = [
    ("none", "None (local *_cookies.txt only)", "بدون (ملفات *_cookies.txt المحلية فقط)"),
    ("firefox", "Firefox", "Firefox (الأكثر استقراراً على ويندوز)"),
    ("chrome", "Google Chrome", "Google Chrome"),
    ("edge", "Microsoft Edge", "Microsoft Edge"),
    ("brave", "Brave", "Brave"),
    ("opera", "Opera", "Opera"),
    ("vivaldi", "Vivaldi", "Vivaldi"),
]

TRANSLATIONS = {
    "ar": {
        "subtitle": "4K · يوتيوب · فيسبوك · إنستجرام · تيك توك · X · +1,000 موقع",
        "update_btn": "🔄 تحديث المحرك",
        "updating_btn": "⏳ جاري التحديث…",
        "settings_btn": "⚙️ الإعدادات",
        "about_tip": "عن البرنامج",
        "theme_tip": "تبديل الوضع الليلي / النهاري",
        "lang_btn": "EN",
        "lang_tip": "Switch interface to English",
        "url_placeholder": "حط اللينك واضغط Enter (أو اسحبه وارميه هنا) عشان نجيبلك الجودات لحد 4K…",
        "paste_btn": "📋 الصق",
        "add_btn": "➕ أضف للقائمة",
        "default_quality": "الجودة الافتراضية:",
        "folder_btn": "📁 مكان الحفظ",
        "playlist_chk": "🎬 قائمة كاملة (Playlist)",
        "subs_chk": "💬 ترجمة (عربي / إنجليزي)",
        "auto_dl_chk": "⚡ تحميل تلقائي عند اللصق",
        "auto_dl_tip": "عند التفعيل: يبدأ التحميل تلقائياً فور لصق أو إضافة أي رابط بالجودة الافتراضية",
        "card_btn_dl": "⬇️ تحميل",
        "card_btn_stop": "⏹ إيقاف",
        "card_btn_retry": "🔄 إعادة التحميل",
        "card_btn_again": "🔄 تحميل مجدداً",
        "card_btn_wait": "⏳ انتظار…",
        "menu_retry": "🔄 إعادة التحميل",
        "set_auto_dl": "⚡ بدء التحميل تلقائياً فور لصق أو إضافة رابط",
        "trim_lbl": "✂️ قص (س:د:ث):",
        "trim_from": "من",
        "trim_to": "إلى",
        "trim_tip": "ساعات : دقائق : ثواني — اضغط على الساعات أو الدقائق أو الثواني واستخدم الأسهم ▲▼ (00:00:00 = الفيديو كامل)",
        "trim_reset_tip": "إلغاء وقت القص (إرجاع إلى 00:00:00)",
        "trim_start_ph": "من 00:30",
        "trim_end_ph": "إلى 01:45",
        "dl_all_btn": "⬇️ تحميل الكل",
        "clear_done_btn": "🧹 تنظيف المنتهي",
        "clear_all_btn": "🗑️ مسح القائمة",
        "stop_all_btn": "⏹ إيقاف الكل",
        "open_last_btn": "📂 افتح آخر ملف",
        "open_folder_btn": "📁 افتح الفولدر",
        "status_ready": "جاهز — حط لينك عشان نجيبلك الجودات والـ Thumbnail فوراً 🙂",
        "status_fetching": "⏳ جاري جلب تفاصيل الفيديو والجودات المتاحة…",
        "status_empty_clip": "الحافظة فاضية 🙃",
        "status_copied": "🔗 تم نسخ الرابط:",
        "status_stopping": "جاري إيقاف التحميل…",
        "status_stopped": "⏹ تم الإيقاف — تقدر تضغط ⬇️ على الكارت عشان تكمل التحميل.",
        "status_updating": "🔄 جاري تحديث محرك yt-dlp لأحدث إصدار…",
        "status_meta_fail": "تعذّر جلب المعاينة — يمكنك التحميل مباشرة بالجودة المختارة",
        "status_dl_active_del": "الفيديو بيتحمّل دلوقتي — وقّفه الأول قبل الحذف.",
        "badge_loading": "⏳ جاري جلب البيانات…",
        "badge_ready": "جاهز للتحميل",
        "badge_waiting": "⏳ في الانتظار",
        "badge_downloading": "⬇️ جاري التحميل…",
        "badge_done": "✅ تم التحميل",
        "badge_failed": "❌ فشل التحميل",
        "badge_stopped": "⏹ متوقف",
        "warn_title": "لحظة",
        "warn_no_url": "حط اللينك الأول 🙂",
        "warn_time_title": "تنسيق الوقت",
        "warn_time_start": "اكتب وقت البداية بصيغة MM:SS أو HH:MM:SS (مثال: 01:20)",
        "warn_time_end": "اكتب وقت النهاية بصيغة MM:SS أو HH:MM:SS (مثال: 03:45)",
        "warn_time_order": "وقت النهاية لازم يكون أكبر من وقت البداية.",
        "settings_title": "إعدادات ALX Media Fetch",
        "set_lang": "لغة الواجهة:",
        "set_theme": "المظهر (Theme):",
        "set_concurrent": "التحميل المتوازي (عدد الفيديوهات معاً):",
        "set_cookies": "استيراد الكوكيز من المتصفح:",
        "set_sponsor": "🛡️ تخطي فقرات الإعلانات المدمجة (SponsorBlock)",
        "set_cookies_note": "ملاحظة: على ويندوز، قد يمنع Chrome/Edge قراءة الكوكيز وهو مفتوح — Firefox يعمل حتى وهو مفتوح.",
        "theme_dark": "داكن (Dark)",
        "theme_light": "فاتح (Light)",
        "close_title": "لسه شغّال!",
        "close_msg": "في تحميلات لسه شغّالة — تقفل برضه؟",
        "no_file_title": "مفيش ملف",
        "no_file_msg": "الملف غير موجود أو تم نقله من مكانه.",
        "menu_dl": "⬇️ تحميل",
        "menu_stop": "⏹ إيقاف",
        "menu_copy": "🔗 نسخ الرابط",
        "menu_del": "🗑️ حذف",
        "update_title": "تحديث المحرك",
        "update_up_to_date": "✅ محرك yt-dlp على أحدث إصدار بالفعل.",
        "update_done": "✅ تم تحديث محرك yt-dlp بنجاح!",
        "update_fail": "تعذّر تحديث yt-dlp حالياً. تأكد من الاتصال بالإنترنت وحاول مرة أخرى.",
        "err_download": "فشل التحميل — تأكد من صحة الرابط أو حدّث محرك yt-dlp من الزر العلوي.",
        "err_unexpected": "حصل خطأ غير متوقع أثناء التشغيل. حاول إعادة المحاولة أو أعد فتح البرنامج.",
        "about_body": (
            "تطبيق مصري مفتوح المصدر (MIT) لتنزيل الفيديوهات حتى 4K والصوتيات والترجمة<br>"
            "من يوتيوب وفيسبوك وإنستجرام وتيك توك وX وأكثر من 1,000 موقع.<br><br>"
            "🛠 Python · PySide6 · yt-dlp · FFmpeg"
        ),
    },
    "en": {
        "subtitle": "4K · YouTube · Facebook · Instagram · TikTok · X · 1,000+ Sites",
        "update_btn": "🔄 Update Engine",
        "updating_btn": "⏳ Updating…",
        "settings_btn": "⚙️ Settings",
        "about_tip": "About ALX Media Fetch",
        "theme_tip": "Toggle Dark / Light Mode",
        "lang_btn": "عربي",
        "lang_tip": "تحويل الواجهة للعربية",
        "url_placeholder": "Paste a link & press Enter (or drag & drop here) to fetch up to 4K…",
        "paste_btn": "📋 Paste",
        "add_btn": "➕ Add to Queue",
        "default_quality": "Default Quality:",
        "folder_btn": "📁 Save Folder",
        "playlist_chk": "🎬 Full Playlist",
        "subs_chk": "💬 Subtitles (AR / EN)",
        "auto_dl_chk": "⚡ Auto-download on paste",
        "auto_dl_tip": "When enabled, pasted or added URLs start downloading automatically with the default quality",
        "card_btn_dl": "⬇️ Download",
        "card_btn_stop": "⏹ Stop",
        "card_btn_retry": "🔄 Retry",
        "card_btn_again": "🔄 Again",
        "card_btn_wait": "⏳ Queued…",
        "menu_retry": "🔄 Retry Download",
        "set_auto_dl": "⚡ Auto-start download immediately when adding/pasting a URL",
        "trim_lbl": "✂️ Trim (H:M:S):",
        "trim_from": "From",
        "trim_to": "To",
        "trim_tip": "Hours : Minutes : Seconds — click H, M, or S and use ▲▼ arrows (00:00:00 = full video)",
        "trim_reset_tip": "Reset trim time (00:00:00)",
        "trim_start_ph": "From 00:30",
        "trim_end_ph": "To 01:45",
        "dl_all_btn": "⬇️ Download All",
        "clear_done_btn": "🧹 Clear Finished",
        "clear_all_btn": "🗑️ Clear All",
        "stop_all_btn": "⏹ Stop All",
        "open_last_btn": "📂 Open Last File",
        "open_folder_btn": "📁 Open Folder",
        "status_ready": "Ready — paste any link to preview thumbnail & qualities up to 4K.",
        "status_fetching": "⏳ Fetching video metadata & available qualities…",
        "status_empty_clip": "Clipboard is empty.",
        "status_copied": "🔗 Link copied:",
        "status_stopping": "Stopping download…",
        "status_stopped": "⏹ Stopped — click ⬇️ on the card to resume anytime.",
        "status_updating": "🔄 Updating yt-dlp engine to the latest version…",
        "status_meta_fail": "Preview unavailable — you can still download directly.",
        "status_dl_active_del": "Item is currently downloading — stop it first before removing.",
        "badge_loading": "⏳ Loading info…",
        "badge_ready": "Ready",
        "badge_waiting": "⏳ Queued",
        "badge_downloading": "⬇️ Downloading…",
        "badge_done": "✅ Completed",
        "badge_failed": "❌ Failed",
        "badge_stopped": "⏹ Stopped",
        "warn_title": "Notice",
        "warn_no_url": "Please paste a URL first.",
        "warn_time_title": "Invalid Timestamp",
        "warn_time_start": "Enter start time as MM:SS or HH:MM:SS (e.g. 01:20).",
        "warn_time_end": "Enter end time as MM:SS or HH:MM:SS (e.g. 03:45).",
        "warn_time_order": "End time must be greater than start time.",
        "settings_title": "ALX Media Fetch Settings",
        "set_lang": "Interface Language:",
        "set_theme": "Theme:",
        "set_concurrent": "Concurrent Downloads:",
        "set_cookies": "Import Browser Cookies:",
        "set_sponsor": "🛡️ Skip in-video sponsors (SponsorBlock)",
        "set_cookies_note": "Note: On Windows, Chrome/Edge may lock cookies while running — Firefox works even while open.",
        "theme_dark": "Dark",
        "theme_light": "Light",
        "close_title": "Downloads Running",
        "close_msg": "Downloads are still active — exit anyway?",
        "no_file_title": "File Not Found",
        "no_file_msg": "The file no longer exists or was moved.",
        "menu_dl": "⬇️ Download",
        "menu_stop": "⏹ Stop",
        "menu_copy": "🔗 Copy URL",
        "menu_del": "🗑️ Remove",
        "update_title": "Engine Update",
        "update_up_to_date": "✅ yt-dlp engine is already up to date.",
        "update_done": "✅ yt-dlp engine updated successfully!",
        "update_fail": "Could not update yt-dlp right now. Check your internet connection and try again.",
        "err_download": "Download failed — check the URL or update the yt-dlp engine.",
        "err_unexpected": "An unexpected error occurred. Please retry or restart the app.",
        "about_body": (
            "100% Open-Source (MIT) desktop downloader for up to 4K video, audio, and subtitles<br>"
            "across YouTube, Facebook, Instagram, TikTok, X, and 1,000+ sites.<br><br>"
            "🛠 Python · PySide6 · yt-dlp · FFmpeg"
        ),
    },
}

STATE_COLORS = {
    "loading": "#8f8fa3",
    "ready": "#58a6ff",
    "waiting": "#d29922",
    "downloading": "#4f8cff",
    "done": "#3fb950",
    "failed": "#ff6b6b",
    "stopped": "#f0883e",
}

PROG_RE = re.compile(
    r"\[download\]\s+([\d.]+)%\s+of\s+~?\s*([\d.]+)(KiB|MiB|GiB)"
    r"(?:\s+at\s+([\d.]+)(KiB|MiB)/s)?"
)
DEST_RE = re.compile(r"\[download\] Destination:\s+(.+)")
MERGE_RE = re.compile(r'\[Merger\] Merging formats into\s+"(.+)"')
AUDIO_RE = re.compile(r"\[ExtractAudio\] Destination:\s+(.+)")
PL_RE = re.compile(r"\[download\] Downloading (?:item|video) (\d+) of (\d+)")
TIME_RE = re.compile(r"^(?:(\d{1,2}):)?(\d{1,2}):(\d{1,2})$")
FINAL_FILE_MARKER = "__ALX_FINAL_FILE__:"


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
        QMessageBox.critical(None, APP_NAME, TRANSLATIONS["ar"]["err_unexpected"])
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
    """Parse flexible timestamps: HH:MM:SS, MM:SS, M:S, '2m', or plain seconds ('90').
    Returns (normalized_str, total_seconds) or (None, None)."""
    raw = (text or "").strip()
    if not raw:
        return None, None
    # Convert Arabic-Indic digits (٠١٢٣٤٥٦٧٨٩) to ASCII digits
    raw = raw.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))
    # Support '2m' / '1.5m' shorthand for minutes
    mm_short = re.match(r"^(\d+(?:\.\d+)?)\s*[mMد]$", raw)
    if mm_short:
        total = int(round(float(mm_short.group(1)) * 60))
        h, rem = divmod(total, 3600)
        mn, sec = divmod(rem, 60)
        norm = f"{h:02d}:{mn:02d}:{sec:02d}" if h else f"{mn:02d}:{sec:02d}"
        return norm, total
    # Support plain integer seconds (e.g. "90" -> "01:30", "15" -> "00:15")
    if re.match(r"^\d+$", raw):
        total = int(raw)
        h, rem = divmod(total, 3600)
        mn, sec = divmod(rem, 60)
        norm = f"{h:02d}:{mn:02d}:{sec:02d}" if h else f"{mn:02d}:{sec:02d}"
        return norm, total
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
    cb = status or (lambda _m: None)
    os.makedirs(TOOLS_DIR, exist_ok=True)
    ytdlp = os.path.join(TOOLS_DIR, "yt-dlp.exe")
    if not os.path.exists(ytdlp):
        cb("🔧 Downloading yt-dlp (first run)…")
        _download(YT_DLP_URL, ytdlp, lambda p: cb(f"🔧 yt-dlp… {p}%"))

    ffmpeg = os.path.join(TOOLS_DIR, "ffmpeg.exe")
    ffprobe = os.path.join(TOOLS_DIR, "ffprobe.exe")
    if not (os.path.exists(ffmpeg) and os.path.exists(ffprobe)):
        cb("🔧 Downloading ffmpeg (first run)…")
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


def cookie_args_for(url, browser_cookies="none"):
    """Return yt-dlp cookie CLI arguments: browser import if enabled, else local *_cookies.txt."""
    if browser_cookies and browser_cookies != "none":
        return ["--cookies-from-browser", browser_cookies]
    ck = os.path.join(BASE_DIR, cookie_name_for(url))
    if os.path.exists(ck):
        return ["--cookies", ck]
    return []


def build_format_options(info):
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

    best_audio_bytes = 0
    for f in formats:
        if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none"):
            best_audio_bytes = max(best_audio_bytes, est_bytes(f))

    height_sizes = {}
    for f in formats:
        h = f.get("height")
        vcodec = f.get("vcodec")
        if not h or vcodec in (None, "none"):
            continue
        for tier in (2160, 1440, 1080, 720, 480, 360):
            if tier - 40 <= h <= tier + 80:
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
        (480, "480p", PRESET_MAP["480p"]),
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

    audio_sz = human_size(best_audio_bytes)
    for label, spec in QUALITY_PRESETS[6:]:
        disp = f"{label}  ·  ~{audio_sz}" if (audio_sz and spec != "audio:wav") else label
        options.append((disp, spec))

    return options


# ══════════════════════════════════════════════════════════════════════
# Background Workers
# ══════════════════════════════════════════════════════════════════════

class MetadataWorker(QThread):
    fetched = Signal(dict)

    def __init__(self, item_id, url, is_playlist=False, browser_cookies="none"):
        super().__init__()
        self.item_id = item_id
        self.url = url
        self.is_playlist = is_playlist
        self.browser_cookies = browser_cookies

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

            cmd += cookie_args_for(self.url, self.browser_cookies)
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
                meta_line = f"🎬 Playlist ({pl_count})"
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
                meta_line = "  ·  ".join(parts) if parts else "Video"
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
    finished_status = Signal(bool, str)  # (ok, status_code: up_to_date | updated | fail)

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
                    self.finished_status.emit(True, "up_to_date")
                else:
                    self.finished_status.emit(True, "updated")
            else:
                self.finished_status.emit(False, "fail")
        except Exception as exc:
            log(f"Update error: {exc}")
            self.finished_status.emit(False, "fail")


class DownloadWorker(QThread):
    progress = Signal(int, int, str)       # (item_id, pct, text)
    done = Signal(int, str, str)           # (item_id, msg, path)
    failed = Signal(int, str)              # (item_id, msg)
    stopped = Signal(int)                  # (item_id,)
    pl_progress = Signal(int, int, int)    # (item_id, done_count, total)

    def __init__(
        self,
        item_id,
        url,
        format_spec,
        outdir,
        download_playlist=False,
        subtitles=False,
        clip_start=None,
        clip_end=None,
        browser_cookies="none",
        sponsorblock=False,
    ):
        super().__init__()
        self.item_id = item_id
        self.url = url
        self.format_spec = format_spec
        self.outdir = outdir
        self.download_playlist = download_playlist
        self.subtitles = subtitles
        self.clip_start = clip_start
        self.clip_end = clip_end
        self.browser_cookies = browser_cookies
        self.sponsorblock = sponsorblock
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
            self.failed.emit(self.item_id, "")

    def _find_ffmpeg_dir(self):
        if os.path.exists(os.path.join(TOOLS_DIR, "ffmpeg.exe")):
            return TOOLS_DIR
        ff = shutil.which("ffmpeg")
        if ff:
            return os.path.dirname(ff)
        return None

    def _build_cmd(self, extra_flags=None, skip_subs=False):
        cmd = ytdlp_base_cmd(lambda m: self.progress.emit(self.item_id, 0, m)) + [self.url]

        playlist_flag = "--yes-playlist" if self.download_playlist else "--no-playlist"
        is_trimmed = bool(self.clip_start or self.clip_end)
        if is_trimmed:
            s_tag = (self.clip_start or "00-00").replace(":", "-")
            e_tag = (self.clip_end or "end").replace(":", "-")
            out_tpl = os.path.join(self.outdir, f"%(title).65B [{s_tag}_{e_tag}].%(ext)s")
        else:
            out_tpl = os.path.join(self.outdir, "%(title).80B.%(ext)s")

        cmd += [
            "--newline",
            "--no-simulate",
            "--print",
            f"after_move:{FINAL_FILE_MARKER}%(filepath)s",
            playlist_flag,
            *(["--ignore-errors"] if self.download_playlist else []),
            "--retries",
            "5",
            "--fragment-retries",
            "5",
            "--extractor-retries",
            "3",
            "--windows-filenames",
            "-o",
            out_tpl,
        ]
        ff_dir = self._find_ffmpeg_dir()
        if ff_dir:
            cmd += ["--ffmpeg-location", ff_dir]

        is_audio = self.format_spec.startswith("audio:")
        if is_audio:
            audio_fmt = self.format_spec.split(":", 1)[1]
            cmd += ["-f", "ba/b", "-x", "--audio-format", audio_fmt]
        else:
            cmd += ["-f", self.format_spec, "--merge-output-format", "mp4"]
            if self.subtitles and not skip_subs:
                cmd += [
                    "--write-subs",
                    "--write-auto-subs",
                    "--sub-langs",
                    "ar,en",
                    "--sleep-subtitles",
                    "2",
                    "--embed-subs",
                ]

        if self.sponsorblock:
            cmd += ["--sponsorblock-remove", "sponsor"]

        if is_trimmed:
            start_s = self.clip_start or "00:00"
            end_s = self.clip_end or "inf"
            cmd += [
                "--download-sections",
                f"*{start_s}-{end_s}",
                "--force-keyframes-at-cuts",
                "--force-overwrites",
            ]

        if extra_flags:
            cmd += extra_flags

        cmd += cookie_args_for(self.url, self.browser_cookies)
        return cmd

    def _exec_ytdlp(self, cmd):
        log("CMD> " + " ".join(cmd))
        proc_env = os.environ.copy()
        proc_env["PYTHONIOENCODING"] = "utf-8"
        proc_env["PYTHONUTF8"] = "1"
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=proc_env,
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
            return -1, deque(), None, None, None

        recent = deque(maxlen=25)
        printed_file, final_file, first_dest = None, None, None
        for line in proc.stdout:
            sline = line.rstrip()
            recent.append(sline)
            if sline.startswith(FINAL_FILE_MARKER):
                cand = sline[len(FINAL_FILE_MARKER):].strip().strip('"')
                if cand and cand != "NA":
                    printed_file = cand
                continue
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
                speed = f" · {m.group(4)}{m.group(5)}/s" if m.group(4) else ""
                self.progress.emit(
                    self.item_id, int(pct), f"{pct:.0f}% / {m.group(2)}{m.group(3)}{speed}"
                )
            pm = PL_RE.search(line)
            if pm:
                self.pl_total = int(pm.group(2))
                if self.pl_total >= 2:
                    self.is_playlist = True
                    self.pl_progress.emit(self.item_id, int(pm.group(1)) - 1, self.pl_total)

        rc = proc.wait()
        self._proc = None
        return rc, recent, printed_file, final_file, first_dest

    def _find_newest_file(self, started_at):
        try:
            cands = []
            for name in os.listdir(self.outdir):
                if name.endswith((".part", ".ytdl", ".temp")):
                    continue
                full = os.path.join(self.outdir, name)
                if os.path.isfile(full):
                    mt = os.path.getmtime(full)
                    if mt >= started_at - 2.0:
                        cands.append((mt, full))
            if cands:
                cands.sort(reverse=True)
                return cands[0][1]
        except Exception:
            pass
        return None

    def _run(self):
        started_at = time.time()
        cmd = self._build_cmd()
        rc, recent, printed_file, final_file, first_dest = self._exec_ytdlp(cmd)

        if self._cancelled:
            self.stopped.emit(self.item_id)
            return

        # If a playlist downloaded items and only exited non-zero due to --ignore-errors skipping 1 unavailable item
        pl_partial_ok = self.is_playlist and bool(printed_file or final_file)

        subs_fallback_used = False
        # If subtitles caused failure (e.g., YouTube HTTP 429 on /api/timedtext or embed error), retry cleanly without subtitles
        if rc != 0 and not self._cancelled and not pl_partial_ok and self.subtitles:
            err_txt = "\n".join(recent).lower()
            if any(k in err_txt for k in ("subtitle", "timedtext", "429", "vtt", "srt", "embed")):
                log("Subtitle fetch/embed failed (likely YouTube 429); retrying video cleanly without subtitles...")
                self.progress.emit(self.item_id, 0, "🔄 تعذّر جلب الترجمة — جاري تحميل الفيديو بدون ترجمة…")
                cmd_nosub = self._build_cmd(skip_subs=True)
                rc, recent, printed_file, final_file, first_dest = self._exec_ytdlp(cmd_nosub)
                if self._cancelled:
                    self.stopped.emit(self.item_id)
                    return
                subs_fallback_used = (rc == 0)
                pl_partial_ok = self.is_playlist and bool(printed_file or final_file)

        # Self-healing automatic retry with cleared yt-dlp cache on first-run transient failure
        if rc != 0 and not self._cancelled and not pl_partial_ok:
            log("First attempt failed; clearing yt-dlp cache and retrying automatically...")
            self.progress.emit(self.item_id, 0, "🔄 جاري إعادة المحاولة تلقائياً…")
            cmd_retry = self._build_cmd(extra_flags=["--rm-cache-dir"], skip_subs=self.subtitles)
            rc, recent, printed_file, final_file, first_dest = self._exec_ytdlp(cmd_retry)
            if self._cancelled:
                self.stopped.emit(self.item_id)
                return
            pl_partial_ok = self.is_playlist and bool(printed_file or final_file)

        if rc == 0 or pl_partial_ok:
            if self.is_playlist:
                self.pl_progress.emit(self.item_id, self.pl_total, self.pl_total)
                self.done.emit(self.item_id, f"✅ Playlist ({self.pl_total})", "")
                return

            # Pick the most reliable existing file path
            shown = None
            for cand in (printed_file, final_file, first_dest):
                if cand and os.path.exists(cand):
                    shown = cand
                    break
            if not shown:
                shown = self._find_newest_file(started_at) or printed_file or final_file or first_dest

            if shown:
                name = re.sub(r"\.f\d+(\.[A-Za-z0-9]+)$", r"\1", os.path.basename(shown))
                self.done.emit(self.item_id, f"✅ {name}", shown)
            else:
                self.done.emit(self.item_id, "✅ Done", "")
        else:
            err_dump = "\n".join(recent)
            log(err_dump)
            try:
                os.makedirs(TOOLS_DIR, exist_ok=True)
                with open(os.path.join(TOOLS_DIR, "last_error.log"), "w", encoding="utf-8") as ef:
                    ef.write(err_dump + "\n")
            except Exception:
                pass
            self.failed.emit(self.item_id, "")


# ══════════════════════════════════════════════════════════════════════
# Settings Dialog
# ══════════════════════════════════════════════════════════════════════

class SettingsDialog(QDialog):
    def __init__(self, parent, lang, theme, max_concurrent, browser_cookies, sponsorblock, auto_download=False):
        super().__init__(parent)
        tr = TRANSLATIONS[lang]
        self.setWindowTitle(tr["settings_title"])
        self.setMinimumWidth(440)
        self.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 18, 18, 16)
        lay.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)

        self.lang_combo = QComboBox()
        self.lang_combo.addItem("العربية (Arabic)", "ar")
        self.lang_combo.addItem("English", "en")
        self.lang_combo.setCurrentIndex(0 if lang == "ar" else 1)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem(tr["theme_dark"], "dark")
        self.theme_combo.addItem(tr["theme_light"], "light")
        self.theme_combo.setCurrentIndex(0 if theme == "dark" else 1)

        self.concurrent_spin = QSpinBox()
        self.concurrent_spin.setRange(1, 3)
        self.concurrent_spin.setValue(max(1, min(3, int(max_concurrent))))

        self.browser_combo = QComboBox()
        for code, en_lbl, ar_lbl in BROWSER_OPTIONS:
            self.browser_combo.addItem(ar_lbl if lang == "ar" else en_lbl, code)
        b_idx = self.browser_combo.findData(browser_cookies)
        if b_idx >= 0:
            self.browser_combo.setCurrentIndex(b_idx)

        form.addRow(tr["set_lang"], self.lang_combo)
        form.addRow(tr["set_theme"], self.theme_combo)
        form.addRow(tr["set_concurrent"], self.concurrent_spin)
        form.addRow(tr["set_cookies"], self.browser_combo)
        lay.addLayout(form)

        note = QLabel(tr["set_cookies_note"])
        note.setWordWrap(True)
        note.setObjectName("cardMeta")
        lay.addWidget(note)

        self.sponsor_chk = QCheckBox(tr["set_sponsor"])
        self.sponsor_chk.setChecked(bool(sponsorblock))
        lay.addWidget(self.sponsor_chk)

        self.auto_dl_chk = QCheckBox(tr["set_auto_dl"])
        self.auto_dl_chk.setChecked(bool(auto_download))
        lay.addWidget(self.auto_dl_chk)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def values(self):
        return {
            "lang": self.lang_combo.currentData(),
            "theme": self.theme_combo.currentData(),
            "max_concurrent": self.concurrent_spin.value(),
            "browser_cookies": self.browser_combo.currentData(),
            "sponsorblock": self.sponsor_chk.isChecked(),
            "auto_download": self.auto_dl_chk.isChecked(),
        }


# ══════════════════════════════════════════════════════════════════════
# Rich Queue Card Widget
# ══════════════════════════════════════════════════════════════════════

class QueueCardWidget(QFrame):
    action_clicked = Signal(int)  # Start or Stop depending on state
    open_clicked = Signal(int)
    copy_clicked = Signal(int)
    remove_clicked = Signal(int)

    def __init__(self, item_id, url, default_quality, tags_text="", lang="ar"):
        super().__init__()
        self.item_id = item_id
        self.state = "loading"
        self.lang = lang
        self.setObjectName("queueCard")

        root = QHBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(12)

        self.thumb = QLabel("🎬")
        self.thumb.setObjectName("thumb")
        self.thumb.setFixedSize(128, 72)
        self.thumb.setAlignment(Qt.AlignCenter)
        root.addWidget(self.thumb)

        mid = QVBoxLayout()
        mid.setSpacing(4)

        self.title_lbl = QLabel(url)
        self.title_lbl.setObjectName("cardTitle")
        self.title_lbl.setToolTip(url)
        mid.addWidget(self.title_lbl)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        self.meta_lbl = QLabel(TRANSLATIONS[lang]["status_fetching"])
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
        self.quality_combo.setMinimumWidth(210)
        self.quality_combo.setFixedHeight(30)
        self.set_quality_options(QUALITY_PRESETS, default_quality)

        self.status_lbl = QLabel(TRANSLATIONS[lang]["badge_loading"])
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

        actions = QVBoxLayout()
        actions.setSpacing(6)
        actions.setAlignment(Qt.AlignVCenter)

        self.btn_dl = QPushButton(TRANSLATIONS[lang]["card_btn_dl"])
        self.btn_dl.setObjectName("cardDlBtn")
        self.btn_dl.setMinimumWidth(116)
        self.btn_dl.setFixedHeight(32)
        self.btn_dl.clicked.connect(lambda: self.action_clicked.emit(self.item_id))

        bot_acts = QHBoxLayout()
        bot_acts.setSpacing(6)
        self.btn_open = QPushButton("📂")
        self.btn_open.setObjectName("iconBtn")
        self.btn_open.setFixedSize(34, 28)
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(lambda: self.open_clicked.emit(self.item_id))

        self.btn_copy = QPushButton("🔗")
        self.btn_copy.setObjectName("iconBtn")
        self.btn_copy.setFixedSize(34, 28)
        self.btn_copy.clicked.connect(lambda: self.copy_clicked.emit(self.item_id))

        self.btn_del = QPushButton("🗑️")
        self.btn_del.setObjectName("iconBtnDanger")
        self.btn_del.setFixedSize(34, 28)
        self.btn_del.clicked.connect(lambda: self.remove_clicked.emit(self.item_id))

        bot_acts.addWidget(self.btn_open)
        bot_acts.addWidget(self.btn_copy)
        bot_acts.addWidget(self.btn_del)

        actions.addWidget(self.btn_dl)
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

    def set_lang(self, lang):
        self.lang = lang
        if self.state != "downloading":
            self.set_status(self.state)

    def set_status(self, state, custom_text=None):
        self.state = state
        tr = TRANSLATIONS[self.lang]
        text = custom_text or tr.get(f"badge_{state}", state)
        color = STATE_COLORS.get(state, "#9aa0b5")
        self.status_lbl.setText(text)
        self.status_lbl.setStyleSheet(f"color: {color}; font-size: 12px; font-weight: 600;")

        is_dl = state == "downloading"
        self.quality_combo.setEnabled(not is_dl)
        self.btn_del.setEnabled(not is_dl)
        if is_dl:
            self.btn_dl.setText(tr["card_btn_stop"])
            self.btn_dl.setObjectName("cardStopBtn")
            self.btn_dl.setEnabled(True)
        elif state in ("failed", "stopped"):
            self.btn_dl.setText(tr["card_btn_retry"])
            self.btn_dl.setObjectName("cardRetryBtn")
            self.btn_dl.setEnabled(True)
        elif state == "done":
            self.btn_dl.setText(tr["card_btn_again"])
            self.btn_dl.setObjectName("cardAgainBtn")
            self.btn_dl.setEnabled(True)
        elif state == "waiting":
            self.btn_dl.setText(tr["card_btn_wait"])
            self.btn_dl.setObjectName("cardDlBtn")
            self.btn_dl.setEnabled(False)
        else:
            self.btn_dl.setText(tr["card_btn_dl"])
            self.btn_dl.setObjectName("cardDlBtn")
            self.btn_dl.setEnabled(True)
        self.btn_dl.style().unpolish(self.btn_dl)
        self.btn_dl.style().polish(self.btn_dl)

        self.card_bar.setVisible(is_dl or state == "done")
        if state == "done":
            self.card_bar.setValue(100)
            self.btn_open.setEnabled(True)
        elif state in ("stopped", "failed", "ready", "waiting"):
            self.card_bar.setValue(0)


# ══════════════════════════════════════════════════════════════════════
# Dark & Light Themes
# ══════════════════════════════════════════════════════════════════════

DARK_STYLE = """
QFrame#card { background: #1c1c28; border: 1px solid #2b2b3d; border-radius: 14px; }
QFrame#queueCard { background: #181824; border: 1px solid #2c2c40; border-radius: 10px; }
QFrame#queueCard:hover { border: 1px solid #414160; }
QLabel#thumb { background: #101018; border: 1px solid #2b2b3d; border-radius: 8px; font-size: 24px; color: #6f6f85; }
QLabel#cardTitle { font-size: 13px; font-weight: 700; color: #f0f2fa; }
QLabel#cardMeta  { font-size: 11px; color: #8f96ad; }
QLabel#cardTags  { font-size: 11px; color: #b39dff; background: #26223d; border-radius: 5px; padding: 1px 6px; font-weight: 600; }
QLabel#title    { font-size: 20px; font-weight: 700; color: #ffffff; }
QLabel#subtitle { color: #8f8fa3; }
QLabel#status   { color: #9aa0b5; }
QLabel#footer   { color: #5c5c70; font-size: 11px; }
QLabel#dev      { color: #9aa0b5; font-size: 12px; }
QLabel#pl       { color: #b39dff; font-weight: 600; }
QLineEdit, QSpinBox { background: #14141d; border: 1px solid #2b2b3d; border-radius: 10px; padding: 8px 12px; font-size: 13px; color: #e8e8f0; }
QFrame#timeBox { background: #14141d; border: 1px solid #2b2b3d; border-radius: 8px; }
QFrame#timeBox:hover { border: 1px solid #4f8cff; }
QLineEdit#timeLine { background: transparent; border: none; border-radius: 0px; padding: 0px 4px; margin: 0px; font-family: "Consolas", "Cascadia Mono", monospace; font-size: 13px; font-weight: 600; color: #e8e8f0; selection-background-color: #4f8cff; selection-color: #ffffff; }
QLineEdit#timeLine:focus { border: none; }
QFrame#aboutDevCard { background: #14141d; border: 1px solid #2b2b3d; border-radius: 10px; }
QFrame#aboutDivider { background: #2b2b3d; max-height: 1px; }
QToolButton#timeStepUp { background: #1e1e2c; color: #cbd5e1; border: none; border-left: 1px solid #2b2b3d; border-bottom: 1px solid #2b2b3d; border-top-right-radius: 7px; font-size: 8px; padding: 0px; }
QToolButton#timeStepDown { background: #1e1e2c; color: #cbd5e1; border: none; border-left: 1px solid #2b2b3d; border-bottom-right-radius: 7px; font-size: 8px; padding: 0px; }
QToolButton#timeStepUp:hover, QToolButton#timeStepDown:hover { background: #2c354d; color: #ffffff; }
QToolButton#timeStepUp:pressed, QToolButton#timeStepDown:pressed { background: #4f8cff; color: #ffffff; }
QLineEdit:focus, QSpinBox:focus { border: 1px solid #4f8cff; }
QComboBox { background: #14141d; border: 1px solid #2b2b3d; border-radius: 8px; padding: 6px 10px; color: #e8e8f0; font-size: 12px; }
QComboBox:hover { border: 1px solid #3d3d55; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: #1c1c28; color: #e8e8f0; selection-background-color: #4f8cff; outline: none; }
QListWidget { background: #111119; border: 1px solid #2b2b3d; border-radius: 10px; padding: 6px; color: #cfcfe0; }
QListWidget::item { background: transparent; margin: 3px 0px; }
QListWidget::item:selected { background: transparent; }
QPushButton { background: #262636; color: #e8e8f0; border: none; border-radius: 9px; padding: 8px 14px; font-size: 13px; }
QPushButton:hover { background: #32324a; }
QPushButton:disabled { background: #1e1e2b; color: #66667a; }
QPushButton#primary { background: #4f8cff; color: #ffffff; font-weight: 700; padding: 9px 18px; }
QPushButton#primary:hover { background: #6b9dff; }
QPushButton#successBtn { background: #238636; color: #ffffff; font-weight: 700; padding: 9px 18px; }
QPushButton#successBtn:hover { background: #2ea043; }
QPushButton#successBtn:disabled { background: #233329; color: #6f8a77; }
QPushButton#stop { background: #3a1e28; color: #ff8a9b; font-weight: 600; padding: 8px 16px; }
QPushButton#stop:hover { background: #4a2531; }
QPushButton#stop:disabled { background: #262636; color: #7c7c92; font-weight: 400; }
QPushButton#iconBtn { background: #262636; border-radius: 7px; padding: 0px; font-size: 14px; }
QPushButton#iconBtn:hover { background: #36364d; }
QPushButton#iconBtnPrimary { background: #238636; color: #ffffff; border-radius: 7px; padding: 0px; font-size: 14px; }
QPushButton#iconBtnPrimary:hover { background: #2ea043; }
QPushButton#iconBtnDanger { background: #3a1e28; color: #ff8a9b; border-radius: 7px; padding: 0px; font-size: 14px; }
QPushButton#iconBtnDanger:hover { background: #522736; }
QPushButton#langBtn { background: #262636; color: #e8e8f0; border-radius: 9px; padding: 4px 12px; font-size: 13px; font-weight: 700; }
QPushButton#langBtn:hover { background: #36364d; }
QPushButton#cardDlBtn { background: #238636; color: #ffffff; border-radius: 8px; padding: 4px 10px; font-size: 12px; font-weight: 700; }
QPushButton#cardDlBtn:hover { background: #2ea043; }
QPushButton#cardDlBtn:disabled { background: #233329; color: #6f8a77; }
QPushButton#cardStopBtn { background: #3a1e28; color: #ff8a9b; border-radius: 8px; padding: 4px 10px; font-size: 12px; font-weight: 700; }
QPushButton#cardStopBtn:hover { background: #522736; }
QPushButton#cardRetryBtn { background: #9e6a03; color: #ffffff; border-radius: 8px; padding: 4px 10px; font-size: 12px; font-weight: 700; }
QPushButton#cardRetryBtn:hover { background: #bb8009; }
QPushButton#cardAgainBtn { background: #262636; color: #cfcfe0; border-radius: 8px; padding: 4px 10px; font-size: 12px; font-weight: 600; }
QPushButton#cardAgainBtn:hover { background: #36364d; }
QCheckBox { color: #cfcfe0; spacing: 7px; font-size: 12px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #3d3d55; background: #14141d; }
QCheckBox::indicator:checked { background: #4f8cff; border-color: #6b9dff; }
QMenu { background: #1c1c28; color: #e8e8f0; border: 1px solid #2b2b3d; border-radius: 8px; padding: 4px; }
QMenu::item { padding: 7px 22px; border-radius: 6px; }
QMenu::item:selected { background: #4f8cff; color: #ffffff; }
QProgressBar { border: none; border-radius: 7px; background: #14141d; height: 16px; text-align: center; color: #cfcfe0; font-size: 11px; }
QProgressBar::chunk { border-radius: 7px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4f8cff, stop:1 #3fb950); }
QDialog { background: #1c1c28; color: #e8e8f0; }
"""

LIGHT_STYLE = """
QFrame#card { background: #ffffff; border: 1px solid #d0d7de; border-radius: 14px; }
QFrame#queueCard { background: #f6f8fa; border: 1px solid #d8dee4; border-radius: 10px; }
QFrame#queueCard:hover { border: 1px solid #0969da; }
QLabel#thumb { background: #eaeef2; border: 1px solid #d0d7de; border-radius: 8px; font-size: 24px; color: #656d76; }
QLabel#cardTitle { font-size: 13px; font-weight: 700; color: #1f2328; }
QLabel#cardMeta  { font-size: 11px; color: #59636e; }
QLabel#cardTags  { font-size: 11px; color: #6639ba; background: #fbefff; border-radius: 5px; padding: 1px 6px; font-weight: 600; }
QLabel#title    { font-size: 20px; font-weight: 700; color: #1f2328; }
QLabel#subtitle { color: #59636e; }
QLabel#status   { color: #59636e; }
QLabel#footer   { color: #656d76; font-size: 11px; }
QLabel#dev      { color: #59636e; font-size: 12px; }
QLabel#pl       { color: #6639ba; font-weight: 600; }
QLineEdit, QSpinBox { background: #ffffff; border: 1px solid #d0d7de; border-radius: 10px; padding: 8px 12px; font-size: 13px; color: #1f2328; }
QFrame#timeBox { background: #ffffff; border: 1px solid #d0d7de; border-radius: 8px; }
QFrame#timeBox:hover { border: 1px solid #0969da; }
QLineEdit#timeLine { background: transparent; border: none; border-radius: 0px; padding: 0px 4px; margin: 0px; font-family: "Consolas", "Cascadia Mono", monospace; font-size: 13px; font-weight: 600; color: #1f2328; selection-background-color: #0969da; selection-color: #ffffff; }
QLineEdit#timeLine:focus { border: none; }
QFrame#aboutDevCard { background: #f6f8fa; border: 1px solid #d0d7de; border-radius: 10px; }
QFrame#aboutDivider { background: #d0d7de; max-height: 1px; }
QToolButton#timeStepUp { background: #f3f4f6; color: #374151; border: none; border-left: 1px solid #d0d7de; border-bottom: 1px solid #d0d7de; border-top-right-radius: 7px; font-size: 8px; padding: 0px; }
QToolButton#timeStepDown { background: #f3f4f6; color: #374151; border: none; border-left: 1px solid #d0d7de; border-bottom-right-radius: 7px; font-size: 8px; padding: 0px; }
QToolButton#timeStepUp:hover, QToolButton#timeStepDown:hover { background: #e5e7eb; color: #0969da; }
QToolButton#timeStepUp:pressed, QToolButton#timeStepDown:pressed { background: #0969da; color: #ffffff; }
QLineEdit:focus, QSpinBox:focus { border: 1px solid #0969da; }
QComboBox { background: #ffffff; border: 1px solid #d0d7de; border-radius: 8px; padding: 6px 10px; color: #1f2328; font-size: 12px; }
QComboBox:hover { border: 1px solid #0969da; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: #ffffff; color: #1f2328; selection-background-color: #0969da; selection-color: #ffffff; outline: none; }
QListWidget { background: #f0f3f6; border: 1px solid #d0d7de; border-radius: 10px; padding: 6px; color: #1f2328; }
QListWidget::item { background: transparent; margin: 3px 0px; }
QListWidget::item:selected { background: transparent; }
QPushButton { background: #eaeef2; color: #1f2328; border: 1px solid #d0d7de; border-radius: 9px; padding: 8px 14px; font-size: 13px; }
QPushButton:hover { background: #dde3e9; }
QPushButton:disabled { background: #f6f8fa; color: #8c959f; }
QPushButton#primary { background: #0969da; color: #ffffff; border: none; font-weight: 700; padding: 9px 18px; }
QPushButton#primary:hover { background: #0860ca; }
QPushButton#successBtn { background: #1f883d; color: #ffffff; border: none; font-weight: 700; padding: 9px 18px; }
QPushButton#successBtn:hover { background: #1a7f37; }
QPushButton#successBtn:disabled { background: #94d3a2; color: #ffffff; }
QPushButton#stop { background: #ffebe9; color: #cf222e; border: 1px solid #ff8182; font-weight: 600; padding: 8px 16px; }
QPushButton#stop:hover { background: #ffd7d5; }
QPushButton#stop:disabled { background: #f6f8fa; color: #8c959f; border-color: #d0d7de; font-weight: 400; }
QPushButton#iconBtn { background: #eaeef2; border: 1px solid #d0d7de; border-radius: 7px; padding: 0px; font-size: 14px; }
QPushButton#iconBtn:hover { background: #d8dee4; }
QPushButton#iconBtnPrimary { background: #1f883d; color: #ffffff; border: none; border-radius: 7px; padding: 0px; font-size: 14px; }
QPushButton#iconBtnPrimary:hover { background: #1a7f37; }
QPushButton#iconBtnDanger { background: #ffebe9; color: #cf222e; border: 1px solid #ff8182; border-radius: 7px; padding: 0px; font-size: 14px; }
QPushButton#iconBtnDanger:hover { background: #ffd7d5; }
QPushButton#langBtn { background: #eaeef2; color: #1f2328; border: 1px solid #d0d7de; border-radius: 9px; padding: 4px 12px; font-size: 13px; font-weight: 700; }
QPushButton#langBtn:hover { background: #d8dee4; }
QPushButton#cardDlBtn { background: #1f883d; color: #ffffff; border: none; border-radius: 8px; padding: 4px 10px; font-size: 12px; font-weight: 700; }
QPushButton#cardDlBtn:hover { background: #1a7f37; }
QPushButton#cardDlBtn:disabled { background: #94d3a2; color: #ffffff; }
QPushButton#cardStopBtn { background: #ffebe9; color: #cf222e; border: 1px solid #ff8182; border-radius: 8px; padding: 4px 10px; font-size: 12px; font-weight: 700; }
QPushButton#cardStopBtn:hover { background: #ffd7d5; }
QPushButton#cardRetryBtn { background: #bf8700; color: #ffffff; border: none; border-radius: 8px; padding: 4px 10px; font-size: 12px; font-weight: 700; }
QPushButton#cardRetryBtn:hover { background: #9a6700; }
QPushButton#cardAgainBtn { background: #eaeef2; color: #1f2328; border: 1px solid #d0d7de; border-radius: 8px; padding: 4px 10px; font-size: 12px; font-weight: 600; }
QPushButton#cardAgainBtn:hover { background: #d8dee4; }
QCheckBox { color: #1f2328; spacing: 7px; font-size: 12px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #afb8c1; background: #ffffff; }
QCheckBox::indicator:checked { background: #0969da; border-color: #0969da; }
QMenu { background: #ffffff; color: #1f2328; border: 1px solid #d0d7de; border-radius: 8px; padding: 4px; }
QMenu::item { padding: 7px 22px; border-radius: 6px; }
QMenu::item:selected { background: #0969da; color: #ffffff; }
QProgressBar { border: 1px solid #d0d7de; border-radius: 7px; background: #eaeef2; height: 16px; text-align: center; color: #1f2328; font-size: 11px; }
QProgressBar::chunk { border-radius: 6px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0969da, stop:1 #1f883d); }
QDialog { background: #ffffff; color: #1f2328; }
"""


def apply_theme(app, mode="dark"):
    app.setStyle("Fusion")
    pal = QPalette()
    if mode == "light":
        pal.setColor(QPalette.Window, QColor("#f6f8fa"))
        pal.setColor(QPalette.WindowText, QColor("#1f2328"))
        pal.setColor(QPalette.Base, QColor("#ffffff"))
        pal.setColor(QPalette.AlternateBase, QColor("#f6f8fa"))
        pal.setColor(QPalette.Text, QColor("#1f2328"))
        pal.setColor(QPalette.Button, QColor("#eaeef2"))
        pal.setColor(QPalette.ButtonText, QColor("#1f2328"))
        pal.setColor(QPalette.Highlight, QColor("#0969da"))
        pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
        app.setPalette(pal)
        app.setStyleSheet(LIGHT_STYLE)
    else:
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
        app.setStyleSheet(DARK_STYLE)


# ══════════════════════════════════════════════════════════════════════
# Main Application Window
# ══════════════════════════════════════════════════════════════════════

class _TimeLineEdit(QLineEdit):
    """QLineEdit with Up/Down arrow and mouse-wheel stepping delegated to parent TimeSpinner."""

    def __init__(self, spinner):
        super().__init__("00:00:00", spinner)
        self._spinner = spinner

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Up:
            self._spinner._step(1)
            return
        if event.key() == Qt.Key_Down:
            self._spinner._step(-1)
            return
        super().keyPressEvent(event)

    def wheelEvent(self, event):
        delta = 1 if event.angleDelta().y() > 0 else -1
        self._spinner._step(delta)
        event.accept()


class TimeSpinner(QFrame):
    """Sleek always-clickable HH:MM:SS picker backed by QLineEdit + high-contrast ▲/▼ buttons."""

    timeChanged = Signal(QTime)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("timeBox")
        self.setLayoutDirection(Qt.LeftToRight)
        self.setFixedHeight(34)
        self.setFixedWidth(122)
        self._last_section = 1  # 0=H, 1=M (default), 2=S

        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 1, 0, 1)
        lay.setSpacing(0)

        self.edit = _TimeLineEdit(self)
        self.edit.setObjectName("timeLine")
        self.edit.setLayoutDirection(Qt.LeftToRight)
        self.edit.setAlignment(Qt.AlignCenter)
        self.edit.setFixedHeight(30)
        self.edit.setInputMask("99:99:99;0")
        self.edit.setText("00:00:00")
        self.edit.textChanged.connect(self._on_text_changed)
        self.edit.editingFinished.connect(self._normalize)
        self.edit.cursorPositionChanged.connect(self._track_section)
        lay.addWidget(self.edit, 1)

        btns = QVBoxLayout()
        btns.setContentsMargins(0, 0, 0, 0)
        btns.setSpacing(0)

        self.up_btn = QToolButton()
        self.up_btn.setObjectName("timeStepUp")
        self.up_btn.setText("▲")
        self.up_btn.setFixedSize(22, 16)
        self.up_btn.setAutoRepeat(True)
        self.up_btn.setAutoRepeatDelay(300)
        self.up_btn.setAutoRepeatInterval(60)
        self.up_btn.setFocusPolicy(Qt.NoFocus)
        self.up_btn.clicked.connect(lambda: self._step(1))

        self.dn_btn = QToolButton()
        self.dn_btn.setObjectName("timeStepDown")
        self.dn_btn.setText("▼")
        self.dn_btn.setFixedSize(22, 16)
        self.dn_btn.setAutoRepeat(True)
        self.dn_btn.setAutoRepeatDelay(300)
        self.dn_btn.setAutoRepeatInterval(60)
        self.dn_btn.setFocusPolicy(Qt.NoFocus)
        self.dn_btn.clicked.connect(lambda: self._step(-1))

        btns.addWidget(self.up_btn)
        btns.addWidget(self.dn_btn)
        lay.addLayout(btns)

    def _track_section(self, _old, new_pos):
        if new_pos <= 2:
            self._last_section = 0
        elif new_pos <= 5:
            self._last_section = 1
        else:
            self._last_section = 2

    def _parse_hms(self):
        parts = self.edit.text().split(":")
        vals = []
        for p in (parts + ["0", "0", "0"])[:3]:
            digits = re.sub(r"\D", "", p)
            vals.append(int(digits) if digits else 0)
        h = max(0, min(23, vals[0]))
        m = max(0, min(59, vals[1]))
        s = max(0, min(59, vals[2]))
        return h, m, s

    def _normalize(self):
        h, m, s = self._parse_hms()
        formatted = f"{h:02d}:{m:02d}:{s:02d}"
        if self.edit.text() != formatted:
            self.edit.blockSignals(True)
            self.edit.setText(formatted)
            self.edit.blockSignals(False)
            self.timeChanged.emit(QTime(h, m, s))

    def _on_text_changed(self, _txt):
        h, m, s = self._parse_hms()
        self.timeChanged.emit(QTime(h, m, s))

    def _step(self, delta):
        sec = self._last_section if self.edit.hasFocus() else self._last_section
        h, m, s = self._parse_hms()
        total = h * 3600 + m * 60 + s
        step_secs = 3600 if sec == 0 else (60 if sec == 1 else 1)
        total = max(0, min(23 * 3600 + 59 * 60 + 59, total + delta * step_secs))
        nh, rem = divmod(total, 3600)
        nm, ns = divmod(rem, 60)
        self.edit.blockSignals(True)
        self.edit.setText(f"{nh:02d}:{nm:02d}:{ns:02d}")
        self.edit.blockSignals(False)
        sel_start = 0 if sec == 0 else (3 if sec == 1 else 6)
        self.edit.setFocus()
        self.edit.setSelection(sel_start, 2)
        self.timeChanged.emit(QTime(nh, nm, ns))

    def time(self):
        h, m, s = self._parse_hms()
        return QTime(h, m, s)

    def setTime(self, t):
        self.edit.blockSignals(True)
        self.edit.setText(f"{t.hour():02d}:{t.minute():02d}:{t.second():02d}")
        self.edit.blockSignals(False)
        self.timeChanged.emit(t)

    def setToolTip(self, tip):
        super().setToolTip(tip)
        self.edit.setToolTip(tip)
        self.up_btn.setToolTip(tip)
        self.dn_btn.setToolTip(tip)


class AboutDialog(QDialog):
    """Custom About dialog featuring app info and a clean founder/maintainer card."""

    def __init__(self, lang="ar", parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.setModal(True)
        self.setFixedWidth(440)
        self.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(14)

        # Header row: App icon + Title & Description
        top = QHBoxLayout()
        top.setSpacing(14)
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(56, 56)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_path = os.path.join(RESOURCE_DIR, "assets", "icon.png")
        if os.path.exists(icon_path):
            pm = QPixmap(icon_path).scaled(56, 56, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            icon_lbl.setPixmap(pm)
        top.addWidget(icon_lbl, 0, Qt.AlignTop)

        info_col = QVBoxLayout()
        info_col.setSpacing(6)
        title_lbl = QLabel(f"<b>{APP_NAME}</b> — v{APP_VERSION}")
        title_lbl.setStyleSheet("font-size: 15px;")
        body_dir = "rtl" if lang == "ar" else "ltr"
        body_lbl = QLabel(f'<div dir="{body_dir}">{TRANSLATIONS[lang]["about_body"]}</div>')
        body_lbl.setWordWrap(True)
        body_lbl.setStyleSheet("font-size: 12px; line-height: 1.4;")
        info_col.addWidget(title_lbl)
        info_col.addWidget(body_lbl)
        top.addLayout(info_col, 1)
        root.addLayout(top)

        # Divider
        div = QFrame()
        div.setObjectName("aboutDivider")
        div.setFrameShape(QFrame.HLine)
        root.addWidget(div)

        # Developer Card with uncropped transparent founder portrait
        dev_card = QFrame()
        dev_card.setObjectName("aboutDevCard")
        dev_lay = QHBoxLayout(dev_card)
        dev_lay.setContentsMargins(12, 10, 12, 10)
        dev_lay.setSpacing(12)

        avatar_lbl = QLabel()
        avatar_lbl.setFixedSize(62, 62)
        avatar_lbl.setAlignment(Qt.AlignCenter | Qt.AlignBottom)
        avatar_path = os.path.join(RESOURCE_DIR, "assets", "yousef_avatar.png")
        if os.path.exists(avatar_path):
            apm = QPixmap(avatar_path).scaled(62, 62, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            avatar_lbl.setPixmap(apm)
            dev_lay.addWidget(avatar_lbl, 0, Qt.AlignVCenter)

        dev_text = QVBoxLayout()
        dev_text.setSpacing(3)
        dev_name = QLabel(f"<b>{DEV_CREDIT}</b>")
        dev_name.setStyleSheet("font-size: 13px;")
        dev_role = QLabel("Founder & Maintainer · ALX FFF")
        dev_role.setObjectName("cardMeta")
        dev_links = QLabel(
            '<a href="https://yousef.alxfff.com/app-store" style="color:#4f8cff; text-decoration:none;">yousef.alxfff.com/app-store</a>'
            '  ·  '
            '<a href="https://github.com/yousefasamir71/alx-media-fetch" style="color:#4f8cff; text-decoration:none;">GitHub</a>'
        )
        dev_links.setOpenExternalLinks(True)
        dev_links.setStyleSheet("font-size: 12px;")
        dev_text.addWidget(dev_name)
        dev_text.addWidget(dev_role)
        dev_text.addWidget(dev_links)
        dev_lay.addLayout(dev_text, 1)
        root.addWidget(dev_card)

        # OK button
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        ok_btn = QPushButton("حسناً" if lang == "ar" else "OK")
        ok_btn.setObjectName("primary")
        ok_btn.setMinimumWidth(86)
        ok_btn.clicked.connect(self.accept)
        btn_row.addWidget(ok_btn)
        root.addLayout(btn_row)


class App(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.setMinimumSize(780, 720)

        self.settings = QSettings("ALX", "MediaFetch")
        self.lang = str(self.settings.value("lang", "ar") or "ar")
        if self.lang not in TRANSLATIONS:
            self.lang = "ar"
        self.theme = str(self.settings.value("theme", "dark") or "dark")
        if self.theme not in ("dark", "light"):
            self.theme = "dark"
        self.max_concurrent = max(1, min(3, int(self.settings.value("max_concurrent", 2))))
        self.browser_cookies = str(self.settings.value("browser_cookies", "none") or "none")
        self.sponsorblock = self.settings.value("sponsorblock", False, type=bool)
        self.auto_download = self.settings.value("auto_download", False, type=bool)

        self.active_workers = {}   # item_id -> DownloadWorker
        self.active_pcts = {}      # item_id -> int
        self.update_worker = None
        self.meta_workers = {}
        self.last_file = ""
        self.queue = []
        self._next_id = 1
        self.setAcceptDrops(True)
        self._maybe_auto_update_engine()

        icon_path = os.path.join(RESOURCE_DIR, ICON_NAME)
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 14)
        root.setSpacing(10)

        # ── Header ──
        header = QHBoxLayout()
        header.setSpacing(6)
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
        self.t1 = QLabel(APP_NAME)
        self.t1.setObjectName("title")
        self.t2 = QLabel()
        self.t2.setObjectName("subtitle")
        titles.addWidget(self.t1)
        titles.addWidget(self.t2)

        header.addWidget(logo)
        header.addSpacing(6)
        header.addLayout(titles)
        header.addStretch()

        self.update_btn = QPushButton()
        self.update_btn.setFixedHeight(34)
        self.settings_btn = QPushButton()
        self.settings_btn.setFixedHeight(34)
        self.theme_btn = QPushButton("☀️" if self.theme == "dark" else "🌙")
        self.theme_btn.setObjectName("iconBtn")
        self.theme_btn.setFixedSize(36, 34)
        self.lang_btn = QPushButton()
        self.lang_btn.setObjectName("langBtn")
        self.lang_btn.setMinimumWidth(64)
        self.lang_btn.setFixedHeight(34)
        self.about_btn = QPushButton("ⓘ")
        self.about_btn.setObjectName("iconBtn")
        self.about_btn.setFixedSize(36, 34)

        header.addWidget(self.update_btn)
        header.addWidget(self.settings_btn)
        header.addWidget(self.theme_btn)
        header.addWidget(self.lang_btn)
        header.addWidget(self.about_btn)
        root.addLayout(header)

        # ── Main Card ──
        card = QFrame()
        card.setObjectName("card")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(16, 16, 16, 16)
        card_lay.setSpacing(10)

        url_row = QHBoxLayout()
        url_row.setSpacing(8)
        self.url = QLineEdit()
        self.url.setMinimumHeight(42)
        self.url.setClearButtonEnabled(True)
        self.paste_btn = QPushButton()
        self.paste_btn.setMinimumHeight(42)
        self.add_btn = QPushButton()
        self.add_btn.setObjectName("primary")
        self.add_btn.setMinimumHeight(42)
        url_row.addWidget(self.url, 1)
        url_row.addWidget(self.paste_btn)
        url_row.addWidget(self.add_btn)
        card_lay.addLayout(url_row)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        self.q_lbl = QLabel()
        self.quality = QComboBox()
        self.quality.addItems([label for label, _ in QUALITY_PRESETS])
        self.quality.setMinimumHeight(36)
        self.folder_btn = QPushButton()
        self.folder_btn.setMinimumHeight(36)
        row1.addWidget(self.q_lbl)
        row1.addWidget(self.quality, 1)
        row1.addWidget(self.folder_btn)
        card_lay.addLayout(row1)

        opts_row = QHBoxLayout()
        opts_row.setSpacing(12)
        self.playlist_chk = QCheckBox()
        self.subs_chk = QCheckBox()
        self.auto_dl_chk = QCheckBox()
        self.trim_lbl = QLabel()
        self.trim_from_lbl = QLabel()
        self.trim_start = TimeSpinner()
        self.trim_to_lbl = QLabel()
        self.trim_end = TimeSpinner()
        self.trim_reset_btn = QPushButton("↺")
        self.trim_reset_btn.setObjectName("iconBtn")
        self.trim_reset_btn.setFixedSize(28, 28)
        self.trim_reset_btn.setEnabled(False)
        self.trim_reset_btn.clicked.connect(self._reset_trim)
        self.trim_start.timeChanged.connect(self._on_trim_changed)
        self.trim_end.timeChanged.connect(self._on_trim_changed)

        opts_row.addWidget(self.playlist_chk)
        opts_row.addWidget(self.subs_chk)
        opts_row.addWidget(self.auto_dl_chk)
        opts_row.addStretch()
        opts_row.addWidget(self.trim_lbl)
        opts_row.addWidget(self.trim_from_lbl)
        opts_row.addWidget(self.trim_start)
        opts_row.addWidget(self.trim_to_lbl)
        opts_row.addWidget(self.trim_end)
        opts_row.addWidget(self.trim_reset_btn)
        card_lay.addLayout(opts_row)

        self.queue_list = QListWidget()
        self.queue_list.setMinimumHeight(220)
        self.queue_list.setSpacing(4)
        self.queue_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.queue_list.customContextMenuRequested.connect(self.show_queue_menu)
        card_lay.addWidget(self.queue_list, 1)

        qbtns = QHBoxLayout()
        qbtns.setSpacing(8)
        self.dl_all_btn = QPushButton()
        self.dl_all_btn.setObjectName("successBtn")
        self.dl_all_btn.setEnabled(False)
        self.clear_btn = QPushButton()
        self.clear_all_btn = QPushButton()
        qbtns.addWidget(self.dl_all_btn)
        qbtns.addWidget(self.clear_btn)
        qbtns.addWidget(self.clear_all_btn)
        qbtns.addStretch()
        self.folder_lbl = QLabel()
        self.folder_lbl.setObjectName("status")
        qbtns.addWidget(self.folder_lbl)
        card_lay.addLayout(qbtns)

        bar_row = QHBoxLayout()
        bar_row.setSpacing(8)
        self.bar = QProgressBar()
        self.bar.setTextVisible(True)
        self.stop_btn = QPushButton()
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

        self.status = QLabel()
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        card_lay.addWidget(self.status)

        row2 = QHBoxLayout()
        self.open_file_btn = QPushButton()
        self.open_file_btn.setMinimumHeight(40)
        self.open_file_btn.setEnabled(False)
        self.open_btn = QPushButton()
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

        # Load saved folder & options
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
        self.auto_dl_chk.setChecked(self.auto_download)

        # Apply initial language & theme
        apply_theme(QApplication.instance(), self.theme)
        self._apply_language()

        # Signals
        self.update_btn.clicked.connect(self.update_engine)
        self.settings_btn.clicked.connect(self.open_settings)
        self.theme_btn.clicked.connect(self.toggle_theme)
        self.lang_btn.clicked.connect(self.toggle_language)
        self.about_btn.clicked.connect(self.show_about)
        self.paste_btn.clicked.connect(self.paste_clipboard)
        self.add_btn.clicked.connect(self.add_to_queue)
        self.url.returnPressed.connect(self.add_to_queue)
        self.folder_btn.clicked.connect(self.pick_folder)
        self.open_btn.clicked.connect(self.open_folder)
        self.open_file_btn.clicked.connect(self.open_file)
        self.dl_all_btn.clicked.connect(self.download_all)
        self.stop_btn.clicked.connect(self.stop_all)
        self.clear_btn.clicked.connect(self.clear_finished)
        self.clear_all_btn.clicked.connect(self.clear_all)
        self.quality.currentTextChanged.connect(
            lambda v: self.settings.setValue("quality", v)
        )
        self.subs_chk.toggled.connect(
            lambda v: self.settings.setValue("subtitles", v)
        )
        self.auto_dl_chk.toggled.connect(self._on_auto_dl_toggled)
        self.url.setFocus()

    def _tr(self, key):
        return TRANSLATIONS[self.lang][key]

    def _apply_language(self):
        self.setLayoutDirection(Qt.RightToLeft if self.lang == "ar" else Qt.LeftToRight)
        self.t2.setText(self._tr("subtitle"))
        if not (self.update_worker and self.update_worker.isRunning()):
            self.update_btn.setText(self._tr("update_btn"))
        self.settings_btn.setText(self._tr("settings_btn"))
        self.theme_btn.setToolTip(self._tr("theme_tip"))
        self.lang_btn.setText(self._tr("lang_btn"))
        self.lang_btn.setToolTip(self._tr("lang_tip"))
        self.about_btn.setToolTip(self._tr("about_tip"))
        self.url.setPlaceholderText(self._tr("url_placeholder"))
        self.paste_btn.setText(self._tr("paste_btn"))
        self.add_btn.setText(self._tr("add_btn"))
        self.q_lbl.setText(self._tr("default_quality"))
        self.folder_btn.setText(self._tr("folder_btn"))
        self.playlist_chk.setText(self._tr("playlist_chk"))
        self.subs_chk.setText(self._tr("subs_chk"))
        self.auto_dl_chk.setText(self._tr("auto_dl_chk"))
        self.auto_dl_chk.setToolTip(self._tr("auto_dl_tip"))
        self.trim_lbl.setText(self._tr("trim_lbl"))
        self.trim_from_lbl.setText(self._tr("trim_from"))
        self.trim_to_lbl.setText(self._tr("trim_to"))
        self.trim_start.setToolTip(self._tr("trim_tip"))
        self.trim_end.setToolTip(self._tr("trim_tip"))
        self.trim_reset_btn.setToolTip(self._tr("trim_reset_tip"))
        self.dl_all_btn.setText(self._tr("dl_all_btn"))
        self.clear_btn.setText(self._tr("clear_done_btn"))
        self.clear_all_btn.setText(self._tr("clear_all_btn"))
        self.stop_btn.setText(self._tr("stop_all_btn"))
        self.open_file_btn.setText(self._tr("open_last_btn"))
        self.open_btn.setText(self._tr("open_folder_btn"))
        if not self.active_workers:
            self.status.setText(self._tr("status_ready"))
        for d in self.queue:
            d["card"].set_lang(self.lang)

    def toggle_theme(self):
        self.theme = "light" if self.theme == "dark" else "dark"
        self.settings.setValue("theme", self.theme)
        self.theme_btn.setText("☀️" if self.theme == "dark" else "🌙")
        apply_theme(QApplication.instance(), self.theme)

    def _on_auto_dl_toggled(self, checked):
        self.auto_download = bool(checked)
        self.settings.setValue("auto_download", self.auto_download)

    def toggle_language(self):
        self.lang = "en" if self.lang == "ar" else "ar"
        self.settings.setValue("lang", self.lang)
        self._apply_language()

    def open_settings(self):
        dlg = SettingsDialog(
            self,
            lang=self.lang,
            theme=self.theme,
            max_concurrent=self.max_concurrent,
            browser_cookies=self.browser_cookies,
            sponsorblock=self.sponsorblock,
            auto_download=self.auto_download,
        )
        if dlg.exec() == QDialog.Accepted:
            vals = dlg.values()
            self.lang = vals["lang"]
            self.theme = vals["theme"]
            self.max_concurrent = vals["max_concurrent"]
            self.browser_cookies = vals["browser_cookies"]
            self.sponsorblock = vals["sponsorblock"]
            self.auto_download = vals["auto_download"]

            self.settings.setValue("lang", self.lang)
            self.settings.setValue("theme", self.theme)
            self.settings.setValue("max_concurrent", self.max_concurrent)
            self.settings.setValue("browser_cookies", self.browser_cookies)
            self.settings.setValue("sponsorblock", self.sponsorblock)
            self.settings.setValue("auto_download", self.auto_download)
            self.auto_dl_chk.blockSignals(True)
            self.auto_dl_chk.setChecked(self.auto_download)
            self.auto_dl_chk.blockSignals(False)

            self.theme_btn.setText("☀️" if self.theme == "dark" else "🌙")
            apply_theme(QApplication.instance(), self.theme)
            self._apply_language()
            self.process_next()

    def _update_folder_label(self):
        short = self.outdir if len(self.outdir) <= 38 else "…" + self.outdir[-36:]
        self.folder_lbl.setText(f"💾 {short}")
        self.folder_lbl.setToolTip(self.outdir)

    def _by_id(self, item_id):
        return next((d for d in self.queue if d["id"] == item_id), None)

    def _refresh_buttons(self):
        has_ready = any(
            d["status"] in ("ready", "loading", "stopped", "failed") for d in self.queue
        )
        self.dl_all_btn.setEnabled(has_ready)
        self.stop_btn.setEnabled(bool(self.active_workers))

    # ══════════ Queue & Metadata ══════════

    def add_to_queue(self, url=None):
        url = (url or self.url.text()).strip()
        if not url:
            QMessageBox.warning(self, self._tr("warn_title"), self._tr("warn_no_url"))
            return
        if "://" not in url:
            url = "https://" + url

        ok_trim, clip_s, clip_e = self._read_trim_values()
        if not ok_trim:
            return

        tags = []
        if self.playlist_chk.isChecked():
            tags.append("🎬 Playlist")
        if self.subs_chk.isChecked():
            tags.append("💬 Subtitles")
        if self.sponsorblock:
            tags.append("🛡️ SponsorBlock")
        if clip_s or clip_e:
            tags.append(f"✂️ {clip_s or '00:00'}–{clip_e or 'END'}")
        tags_text = "  ".join(tags)

        item_id = self._next_id
        self._next_id += 1
        default_q = self.quality.currentText()

        card = QueueCardWidget(item_id, url, default_q, tags_text=tags_text, lang=self.lang)
        card.action_clicked.connect(self.on_card_action)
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
            "sponsorblock": self.sponsorblock,
            "clip_start": clip_s,
            "clip_end": clip_e,
            "status": "loading",
            "path": "",
            "item": list_item,
            "card": card,
        }
        self.queue.append(entry)

        self.url.clear()
        # Keep trim controls intact if user wants to adjust before clicking Download
        self.url.setFocus()
        self._refresh_buttons()
        self.status.setText(self._tr("status_fetching"))

        mw = MetadataWorker(
            item_id, url, is_playlist=entry["playlist"], browser_cookies=self.browser_cookies
        )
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
            self.status.setText(f"✅ {data['title'][:75]}")
        else:
            card.meta_lbl.setText(self._tr("status_meta_fail"))
            if d["status"] == "loading":
                d["status"] = "ready"
                card.set_status("ready")
        self._refresh_buttons()
        if self.auto_download and d["status"] == "ready":
            self.queue_single_item(d["id"])

    def on_card_action(self, item_id):
        d = self._by_id(item_id)
        if not d:
            return
        if d["status"] == "downloading":
            self.stop_single_item(item_id)
        else:
            self.queue_single_item(item_id)

    def _on_trim_changed(self, _t=None):
        ts = self.trim_start.time()
        te = self.trim_end.time()
        active = (ts != QTime(0, 0, 0)) or (te != QTime(0, 0, 0))
        self.trim_reset_btn.setEnabled(active)

    def _reset_trim(self):
        self.trim_start.setTime(QTime(0, 0, 0))
        self.trim_end.setTime(QTime(0, 0, 0))
        self.trim_reset_btn.setEnabled(False)

    def _read_trim_values(self):
        """Read TimeSpinner start/end. 00:00:00 on both means full video. Returns (ok, clip_s, clip_e)."""
        ts = self.trim_start.time()
        te = self.trim_end.time()
        sec_s = ts.hour() * 3600 + ts.minute() * 60 + ts.second()
        sec_e = te.hour() * 3600 + te.minute() * 60 + te.second()
        if sec_s == 0 and sec_e == 0:
            return True, None, None
        if sec_e > 0 and sec_e <= sec_s:
            QMessageBox.warning(self, self._tr("warn_time_title"), self._tr("warn_time_order"))
            return False, None, None
        fmt_t = lambda t: t.toString("HH:mm:ss") if t.hour() > 0 else t.toString("mm:ss")
        clip_s = fmt_t(ts) if sec_s > 0 else "00:00"
        clip_e = fmt_t(te) if sec_e > 0 else None
        return True, clip_s, clip_e

    def _apply_live_trim_if_entered(self, entries):
        """Sync live options (Playlist, Subtitles, SponsorBlock, Trim) to queued entries before downloading."""
        ok_trim, clip_s, clip_e = self._read_trim_values()
        if not ok_trim:
            return False
        want_pl = self.playlist_chk.isChecked()
        want_subs = self.subs_chk.isChecked()
        want_sb = self.sponsorblock
        for d in entries:
            d["playlist"] = want_pl
            d["subtitles"] = want_subs
            d["sponsorblock"] = want_sb
            d["clip_start"] = clip_s if (clip_s or clip_e) else None
            d["clip_end"] = clip_e if (clip_s or clip_e) else None
            tags = []
            if want_pl:
                tags.append("🎬 Playlist")
            if want_subs:
                tags.append("💬 Subtitles")
            if want_sb:
                tags.append("🛡️ SponsorBlock")
            if clip_s or clip_e:
                tags.append(f"✂️ {clip_s or '00:00'}–{clip_e or 'END'}")
            if hasattr(d["card"], "tags_lbl"):
                tag_txt = "  ".join(tags)
                d["card"].tags_lbl.setText(tag_txt)
                d["card"].tags_lbl.setVisible(bool(tag_txt))
        return True

    def queue_single_item(self, item_id):
        d = self._by_id(item_id)
        if not d or d["status"] == "downloading":
            return
        if not self._apply_live_trim_if_entered([d]):
            return
        d["status"] = "waiting"
        d["card"].set_status("waiting")
        self._refresh_buttons()
        self.process_next()

    def stop_single_item(self, item_id):
        w = self.active_workers.get(item_id)
        if w and w.isRunning():
            w.cancel()
            self.status.setText(self._tr("status_stopping"))

    def download_all(self):
        targets = [d for d in self.queue if d["status"] in ("ready", "loading", "stopped", "failed", "done")]
        pending_targets = [d for d in self.queue if d["status"] in ("ready", "loading", "stopped", "failed")]
        active_list = pending_targets or (targets if self.trim_chk.isChecked() else [])
        if not active_list:
            return
        if not self._apply_live_trim_if_entered(active_list):
            return
        for d in active_list:
            d["status"] = "waiting"
            d["card"].set_status("waiting")
        self._refresh_buttons()
        self.process_next()

    def process_next(self):
        while len(self.active_workers) < self.max_concurrent:
            next_entry = next((d for d in self.queue if d["status"] == "waiting"), None)
            if not next_entry:
                break
            iid = next_entry["id"]
            next_entry["status"] = "downloading"
            next_entry["card"].set_status("downloading")
            self.status.setStyleSheet("")
            self.active_pcts[iid] = 0

            fmt_spec = next_entry["card"].selected_format_spec()
            worker = DownloadWorker(
                iid,
                next_entry["url"],
                fmt_spec,
                self.outdir,
                download_playlist=next_entry["playlist"],
                subtitles=next_entry["subtitles"],
                clip_start=next_entry["clip_start"],
                clip_end=next_entry["clip_end"],
                browser_cookies=self.browser_cookies,
                sponsorblock=next_entry.get("sponsorblock", self.sponsorblock),
            )
            worker.progress.connect(self.on_prog)
            worker.done.connect(self.on_done)
            worker.failed.connect(self.on_fail)
            worker.stopped.connect(self.on_stopped)
            worker.pl_progress.connect(self.on_pl_progress)
            worker.finished.connect(lambda _id=iid: self._on_worker_finished(_id))
            self.active_workers[iid] = worker
            worker.start()

        self._refresh_buttons()

    def _on_worker_finished(self, item_id):
        self.active_workers.pop(item_id, None)
        self.active_pcts.pop(item_id, None)
        self._refresh_buttons()
        self.process_next()

    # ══════════ Card & Menu Actions ══════════

    def copy_card_link(self, item_id):
        d = self._by_id(item_id)
        if not d:
            return
        QApplication.clipboard().setText(d["url"])
        self.status.setStyleSheet("")
        self.status.setText(f"{self._tr('status_copied')} {d['url']}")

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
            self.status.setText(self._tr("status_dl_active_del"))
            return
        row = self.queue_list.row(d["item"])
        if row >= 0:
            self.queue_list.takeItem(row)
        self.queue.remove(d)
        self._refresh_buttons()

    def clear_finished(self):
        for d in list(self.queue):
            if d["status"] in ("done", "failed", "stopped"):
                row = self.queue_list.row(d["item"])
                if row >= 0:
                    self.queue_list.takeItem(row)
                self.queue.remove(d)
        self._refresh_buttons()

    def clear_all(self):
        for d in list(self.queue):
            if d["status"] != "downloading":
                row = self.queue_list.row(d["item"])
                if row >= 0:
                    self.queue_list.takeItem(row)
                self.queue.remove(d)
        self._refresh_buttons()

    def show_queue_menu(self, pos):
        item = self.queue_list.itemAt(pos)
        if item is None:
            return
        d = next((x for x in self.queue if x["item"] is item), None)
        if not d:
            return
        menu = QMenu(self)
        dl_lbl = self._tr("menu_retry") if d["status"] in ("failed", "stopped") else self._tr("menu_dl")
        act_dl = menu.addAction(dl_lbl) if d["status"] != "downloading" else None
        act_stop = menu.addAction(self._tr("menu_stop")) if d["status"] == "downloading" else None
        act_copy = menu.addAction(self._tr("menu_copy"))
        act_del = menu.addAction(self._tr("menu_del")) if d["status"] != "downloading" else None
        chosen = menu.exec(self.queue_list.viewport().mapToGlobal(pos))
        if chosen is act_copy:
            self.copy_card_link(d["id"])
        elif act_dl and chosen is act_dl:
            self.queue_single_item(d["id"])
        elif act_stop and chosen is act_stop:
            self.stop_single_item(d["id"])
        elif act_del and chosen is act_del:
            self.remove_card(d["id"])

    # ══════════ Worker Callbacks ══════════

    def on_prog(self, item_id, pct, txt):
        d = self._by_id(item_id)
        if d:
            d["card"].card_bar.setValue(pct)
            d["card"].set_status("downloading", f"⬇️ {txt}")
        self.active_pcts[item_id] = pct
        if self.active_pcts:
            avg = int(sum(self.active_pcts.values()) / len(self.active_pcts))
            self.bar.setValue(avg)
        n = len(self.active_workers)
        prefix = f"[{n} active] " if n > 1 else ""
        self.status.setText(f"{prefix}{txt}")

    def on_done(self, item_id, msg, path):
        d = self._by_id(item_id)
        if d:
            d["status"] = "done"
            d["path"] = path
            d["card"].set_status("done")
        if path:
            self.last_file = path
            self.open_file_btn.setEnabled(True)
        self.status.setStyleSheet("")
        self.status.setText(msg)
        if len(self.active_workers) <= 1:
            self.bar.setValue(100)

    def on_fail(self, item_id, msg):
        d = self._by_id(item_id)
        if d:
            d["status"] = "failed"
            d["card"].set_status("failed")
        self.status.setStyleSheet("color:#ff6b6b;")
        self.status.setText(msg or self._tr("err_download"))

    def on_stopped(self, item_id):
        d = self._by_id(item_id)
        if d:
            d["status"] = "stopped"
            d["card"].set_status("stopped")
        self.status.setStyleSheet("")
        if len(self.active_workers) <= 1:
            self.bar.setValue(0)
        self.status.setText(self._tr("status_stopped"))

    def on_pl_progress(self, item_id, done_count, total):
        if total < 2:
            return
        self.pl_label.setText(f"🎬 Playlist: {done_count} / {total}")
        self.pl_label.setVisible(True)
        d = self._by_id(item_id)
        if d:
            pct = int(done_count * 100 / total)
            d["card"].card_bar.setValue(pct)

    # ══════════ Toolbar & System Actions ══════════

    def _maybe_auto_update_engine(self):
        """Silently check/update yt-dlp in background once every 24h on startup (no popup)."""
        try:
            last_ts = float(self.settings.value("last_engine_check", 0) or 0)
        except (TypeError, ValueError):
            last_ts = 0.0
        if time.time() - last_ts < 86400:
            return
        self.settings.setValue("last_engine_check", int(time.time()))
        self._bg_update_worker = UpdateEngineWorker()
        self._bg_update_worker.finished_status.connect(
            lambda ok, code: log(f"Background engine check: ok={ok}, code={code}")
        )
        self._bg_update_worker.start()

    def update_engine(self):
        if self.update_worker and self.update_worker.isRunning():
            return
        self.update_btn.setEnabled(False)
        self.update_btn.setText(self._tr("updating_btn"))
        self.status.setStyleSheet("")
        self.status.setText(self._tr("status_updating"))
        self.settings.setValue("last_engine_check", int(time.time()))
        self.update_worker = UpdateEngineWorker()
        self.update_worker.finished_status.connect(self._on_engine_updated)
        self.update_worker.start()

    def _on_engine_updated(self, ok, code):
        self.update_btn.setEnabled(True)
        self.update_btn.setText(self._tr("update_btn"))
        msg_key = (
            "update_up_to_date" if code == "up_to_date"
            else "update_done" if ok
            else "update_fail"
        )
        msg = self._tr(msg_key)
        self.status.setStyleSheet("" if ok else "color:#ff6b6b;")
        self.status.setText(msg)
        if ok:
            QMessageBox.information(self, self._tr("update_title"), msg)
        else:
            QMessageBox.warning(self, self._tr("update_title"), msg)

    def stop_all(self):
        for w in list(self.active_workers.values()):
            if w.isRunning():
                w.cancel()
        for d in self.queue:
            if d["status"] == "waiting":
                d["status"] = "stopped"
                d["card"].set_status("stopped")
        self.status.setText(self._tr("status_stopping"))
        self._refresh_buttons()

    def paste_clipboard(self):
        text = QApplication.clipboard().text().strip()
        if text:
            self.url.setText(text)
            self.add_to_queue(text)
        else:
            self.status.setText(self._tr("status_empty_clip"))

    def pick_folder(self):
        d = QFileDialog.getExistingDirectory(self, self._tr("folder_btn"), self.outdir)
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
            QMessageBox.information(self, self._tr("no_file_title"), self._tr("no_file_msg"))
            return
        norm = os.path.normpath(os.path.abspath(path))
        if sys.platform == "win32":
            # Proper quoting prevents Windows Explorer from falling back to Documents on brackets/spaces
            subprocess.Popen(f'explorer /select,"{norm}"')
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", norm])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(norm)])

    def open_file(self):
        path = self.last_file
        if not (path and os.path.exists(path)):
            QMessageBox.information(self, self._tr("no_file_title"), self._tr("no_file_msg"))
            return
        norm = os.path.normpath(os.path.abspath(path))
        if sys.platform == "win32" and hasattr(os, "startfile"):
            os.startfile(norm)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", norm])
        else:
            subprocess.Popen(["xdg-open", norm])

    def show_about(self):
        dlg = AboutDialog(self.lang, self)
        dlg.exec()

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
        running = [w for w in self.active_workers.values() if w.isRunning()]
        if running:
            r = QMessageBox.question(
                self,
                self._tr("close_title"),
                self._tr("close_msg"),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if r != QMessageBox.Yes:
                event.ignore()
                return
            for w in running:
                try:
                    w.cancel()
                    w.wait(2500)
                    if w.isRunning():
                        w.terminate()
                        w.wait(1500)
                except Exception:
                    pass
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    icon_path = os.path.join(RESOURCE_DIR, ICON_NAME)
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))
    w = App()
    w.show()
    sys.exit(app.exec())