import os
import re
import subprocess
import sys
import tempfile
import traceback
import urllib.request
import zipfile
from collections import deque

from PySide6.QtCore import QSettings, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPalette, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox,
    QProgressBar, QPushButton, QVBoxLayout, QWidget,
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
APP_VERSION = "1.3.0"
DEV_CREDIT = "Developed by Eng. Yousef Samir"
ICON_NAME = "assets/icon.ico"
LOGO_PNG_NAME = "assets/icon.png"

TOOLS_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA") or BASE_DIR, "ALXMediaTools"
)
YT_DLP_URL = "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"
FFMPEG_ZIP_URL = "https://github.com/zackees/ffmpeg_bins/raw/main/v8.0/win32.zip"
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

QUALITIES = {
    "1080p (أعلى)": "bv*[vcodec^=avc1][height<=1080]+ba/b[height<=1080]/b",
    "720p":         "bv*[vcodec^=avc1][height<=720]+ba/b[height<=720]/b",
    "480p (أخف)":   "bv*[vcodec^=avc1][height<=480]+ba/b[height<=480]/b",
    "صوت فقط MP3":  "audio",
}

STATUS_ICONS = {"waiting": "⏳", "downloading": "⬇️",
                "done": "✅", "failed": "❌", "stopped": "⏹"}

PROG_RE = re.compile(
    r"\[download\]\s+([\d.]+)%\s+of\s+~?\s*([\d.]+)(KiB|MiB|GiB)"
    r"(?:\s+at\s+([\d.]+)(KiB|MiB)/s)?"
)
DEST_RE = re.compile(r"\[download\] Destination:\s+(.+)")
MERGE_RE = re.compile(r'\[Merger\] Merging formats into\s+"(.+)"')
AUDIO_RE = re.compile(r"\[ExtractAudio\] Destination:\s+(.+)")
# v1.3.0: سطر البلايليست بتاع yt-dlp — بيطلع قبل كل فيديو في القائمة
# (النسخ الجديدة بتكتب item والقديمة video — بنغطي الاتنين)
PL_RE = re.compile(r"\[download\] Downloading (?:item|video) (\d+) of (\d+)")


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


def _download(url, dest, cb=None):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    part = dest + ".part"

    def hook(n, bs, total):
        if cb and total > 0:
            cb(min(99, int(n * bs * 100 / total)))

    urllib.request.urlretrieve(url, part, reporthook=hook)
    os.replace(part, dest)


def ensure_exe_tools(status):
    """ينزّل yt-dlp.exe و ffmpeg مرة واحدة بس — وبعدها كل تشغيلة offline"""
    os.makedirs(TOOLS_DIR, exist_ok=True)
    ytdlp = os.path.join(TOOLS_DIR, "yt-dlp.exe")
    if not os.path.exists(ytdlp):
        status("🔧 بنزّل yt-dlp — أول مرة بس…")
        _download(YT_DLP_URL, ytdlp, lambda p: status(f"🔧 yt-dlp… {p}%"))

    ffmpeg = os.path.join(TOOLS_DIR, "ffmpeg.exe")
    ffprobe = os.path.join(TOOLS_DIR, "ffprobe.exe")
    if not (os.path.exists(ffmpeg) and os.path.exists(ffprobe)):
        status("🔧 بنزّل ffmpeg — أول مرة بس…")
        with tempfile.TemporaryDirectory() as td:
            zpath = os.path.join(td, "ffmpeg.zip")
            _download(FFMPEG_ZIP_URL, zpath, lambda p: status(f"🔧 ffmpeg… {p}%"))
            with zipfile.ZipFile(zpath) as zf:
                for name in zf.namelist():
                    base = os.path.basename(name).lower()
                    if base in ("ffmpeg.exe", "ffprobe.exe"):
                        with zf.open(name) as src, \
                                open(os.path.join(TOOLS_DIR, base), "wb") as dst:
                            dst.write(src.read())
    return ytdlp


def cookie_name_for(url):
    """ملف الكوكيز المناسب للموقع — المش موجود بيتتجاهل بصمت"""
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


class Worker(QThread):
    progress = Signal(int, str)
    done = Signal(str, str)      # (الرسالة، مسار الملف النهائي)
    failed = Signal(str)
    stopped = Signal(str)        # (v1.3.0) لينك العنصر اللي المستخدم أيقفه
    pl_progress = Signal(int, int)  # (v1.3.0) بروجريس البلايليست: (خلص كام، الإجمالي)

    def __init__(self, url, quality, outdir, download_playlist=False):
        super().__init__()
        self.url, self.quality, self.outdir = url, quality, outdir
        self.download_playlist = download_playlist
        self._proc = None
        self._cancelled = False
        self.is_playlist = False   # الرابط طلع منّه قائمة تشغيل فعلًا
        self.pl_total = 0          # عدد فيديوهات القائمة

    # ── v1.3.0: إيقاف التحميل الحالي ──
    def cancel(self):
        """يقتل عملية yt-dlp — الخيط بيبعث stopped بدل failed"""
        self._cancelled = True
        p = self._proc
        if p is None or p.poll() is not None:
            return
        try:
            if os.name == "nt":
                # /T = قتل شجرة العمليات كلها — عشان ffmpeg اللي بيشتغل
                # في مرحلة الدمج ميفضلش معلّق بعد ما yt-dlp يموت
                subprocess.run(
                    ["taskkill", "/PID", str(p.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=CREATE_NO_WINDOW, timeout=5)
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
            self.failed.emit("خطأ غير متوقع — شوف الكونسول")

    def _run(self):
        fmt = QUALITIES[self.quality]

        if FROZEN:
            ytdlp = ensure_exe_tools(lambda m: self.progress.emit(0, m))
            cmd = [ytdlp, self.url]
        else:
            cmd = [sys.executable, "-m", "yt_dlp", self.url]

        playlist_flag = "--yes-playlist" if self.download_playlist else "--no-playlist"
        cmd += [
            "--newline", playlist_flag, "--retries", "3",
            "--windows-filenames",
            "-o", os.path.join(self.outdir, "%(title).80B.%(ext)s"),
        ]
        if FROZEN and os.path.exists(os.path.join(TOOLS_DIR, "ffmpeg.exe")):
            cmd += ["--ffmpeg-location", TOOLS_DIR]

        if fmt == "audio":
            cmd += ["-f", "ba/b", "-x", "--audio-format", "mp3"]
        else:
            cmd += ["-f", fmt, "--merge-output-format", "mp4"]

        ck = os.path.join(BASE_DIR, cookie_name_for(self.url))
        if os.path.exists(ck):
            cmd += ["--cookies", ck]

        log("CMD> " + " ".join(cmd))

        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
            creationflags=CREATE_NO_WINDOW,
        )
        self._proc = proc

        # لو المستخدم دوس إيقاف في اللحظة اللي العملية بدأت فيها
        # (الزرار بيتفتح قبل ما الـ Popen يخلص) — نقفل فورًا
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
                self.progress.emit(int(pct),
                                   f"{pct:.0f}% من {m.group(2)}{m.group(3)}{speed}")
            # ── v1.3.0: بروجريس البلايليست ──
            # "Downloading item N of M" معناها الفيديوهات 1..N-1 خلصت
            pm = PL_RE.search(line)
            if pm:
                self.pl_total = int(pm.group(2))
                if self.pl_total >= 2:
                    self.is_playlist = True
                    self.pl_progress.emit(int(pm.group(1)) - 1, self.pl_total)
        proc.wait()
        self._proc = None

        # المستخدم أيقف — ده إلغاء مقصود، مش فشل
        if self._cancelled:
            self.stopped.emit(self.url)
            return

        if proc.returncode == 0:
            # ── v1.3.0: رسالة إتمام مخصوصة للبلايليست ──
            if self.is_playlist:
                self.pl_progress.emit(self.pl_total, self.pl_total)
                self.done.emit(
                    f"✅ خلصت القائمة كاملة — {self.pl_total} فيديو في: {self.outdir}",
                    "")
                return
            shown = final_file or first_dest
            if shown:
                name = re.sub(r"\.f\d+(\.[A-Za-z0-9]+)$", r"\1",
                              os.path.basename(shown))
                self.done.emit(f"✅ نزل: {name}", shown)
            else:
                self.done.emit(f"✅ خلص — الفولدر: {self.outdir}", "")
        else:
            tail = "\n".join(list(recent)[-8:])
            self.failed.emit(f"فشل التحميل:\n{tail}")


STYLE = """
QFrame#card {
    background: #1c1c28; border: 1px solid #2b2b3d; border-radius: 14px;
}
QLabel#title    { font-size: 20px; font-weight: 700; color: #ffffff; }
QLabel#subtitle { color: #8f8fa3; }
QLabel#status   { color: #9aa0b5; }
QLabel#footer   { color: #5c5c70; font-size: 11px; }
QLabel#dev      { color: #9aa0b5; font-size: 12px; }

QLineEdit {
    background: #14141d; border: 1px solid #2b2b3d; border-radius: 10px;
    padding: 11px 14px; font-size: 14px; color: #e8e8f0;
}
QLineEdit:focus { border: 1px solid #4f8cff; }

QComboBox {
    background: #14141d; border: 1px solid #2b2b3d; border-radius: 10px;
    padding: 9px 12px; color: #e8e8f0;
}
QComboBox:hover { border: 1px solid #3d3d55; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView {
    background: #1c1c28; color: #e8e8f0;
    selection-background-color: #4f8cff; outline: none;
}

QListWidget {
    background: #14141d; border: 1px solid #2b2b3d; border-radius: 10px;
    padding: 6px; color: #cfcfe0; font-size: 13px;
}
QListWidget::item { padding: 7px; border-radius: 6px; }
QListWidget::item:selected { background: #26304d; }
QListWidget::item:hover { background: #1e1e2e; }

QPushButton {
    background: #262636; color: #e8e8f0; border: none;
    border-radius: 10px; padding: 10px 16px;
}
QPushButton:hover  { background: #32324a; }

QPushButton#primary {
    background: #4f8cff; color: #ffffff; font-weight: 700; padding: 11px 26px;
}
QPushButton#primary:hover    { background: #6b9dff; }
QPushButton#primary:disabled { background: #2c2c40; color: #7c7c92; }

QPushButton#stop {
    background: #3a1e28; color: #ff8a9b; font-weight: 600; padding: 9px 16px;
}
QPushButton#stop:hover    { background: #4a2531; }
QPushButton#stop:disabled { background: #262636; color: #7c7c92; font-weight: 400; }

QMenu {
    background: #1c1c28; color: #e8e8f0;
    border: 1px solid #2b2b3d; border-radius: 8px; padding: 4px;
}
QMenu::item { padding: 7px 22px; border-radius: 6px; }
QMenu::item:selected { background: #4f8cff; color: #ffffff; }

QLabel#pl { color: #b39dff; font-weight: 600; }
QCheckBox { color: #cfcfe0; spacing: 8px; font-size: 13px; }
QCheckBox::indicator {
    width: 16px; height: 16px; border-radius: 4px;
    border: 1px solid #3d3d55; background: #14141d;
}
QCheckBox::indicator:checked { background: #4f8cff; border-color: #6b9dff; }

QProgressBar {
    border: none; border-radius: 7px; background: #14141d;
    height: 16px; text-align: center; color: #cfcfe0; font-size: 11px;
}
QProgressBar::chunk {
    border-radius: 7px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                stop:0 #4f8cff, stop:1 #8f6bff);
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


class App(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(640, 620)
        self.worker = None
        self.current = None
        self.last_file = ""
        self.pl_done, self.pl_total = 0, 0   # v1.3.0: بروجريس البلايليست الحالي
        self.queue = []            # 🧠 مصدر الحقيقة — الديكتات كلها هنا
        self.setAcceptDrops(True)

        icon_path = os.path.join(RESOURCE_DIR, ICON_NAME)
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 16)
        root.setSpacing(12)

        # ── الهيدر ──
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
        t1 = QLabel(APP_NAME); t1.setObjectName("title")
        t2 = QLabel("يوتيوب · فيسبوك · إنستجرام · تيك توك · X"); t2.setObjectName("subtitle")
        titles.addWidget(t1); titles.addWidget(t2)
        header.addWidget(logo)
        header.addSpacing(8)
        header.addLayout(titles)
        header.addStretch()

        self.about_btn = QPushButton("ⓘ")
        self.about_btn.setFixedSize(34, 34)
        self.about_btn.setToolTip("عن البرنامج")
        header.addWidget(self.about_btn)
        root.addLayout(header)

        # ── الكارت الرئيسي ──
        card = QFrame(); card.setObjectName("card")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(18, 18, 18, 18)
        card_lay.setSpacing(12)

        url_row = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText("حط اللينك واضغط Enter (أو اسحبه وارميه هنا)…")
        self.url.setMinimumHeight(44)
        self.url.setClearButtonEnabled(True)
        self.paste_btn = QPushButton("📋 الصق")
        self.paste_btn.setMinimumHeight(44)
        self.add_btn = QPushButton("➕ أضف")
        self.add_btn.setObjectName("primary")
        self.add_btn.setMinimumHeight(44)
        url_row.addWidget(self.url, 1)
        url_row.addWidget(self.paste_btn)
        url_row.addWidget(self.add_btn)
        card_lay.addLayout(url_row)

        row1 = QHBoxLayout()
        self.quality = QComboBox()
        self.quality.addItems(QUALITIES.keys())
        self.quality.setMinimumHeight(40)
        self.folder_btn = QPushButton("📁 مكان الحفظ")
        self.folder_btn.setMinimumHeight(40)
        row1.addWidget(self.quality, 1)
        row1.addWidget(self.folder_btn)
        card_lay.addLayout(row1)

        self.playlist_chk = QCheckBox("🎬 تحميل القائمة كاملة (Playlist)")
        self.playlist_chk.setChecked(False)
        self.playlist_chk.setToolTip(
            "عند التفعيل: لو الرابط يحتوي على قائمة تشغيل، يتم تحميل القائمة بالكامل")
        card_lay.addWidget(self.playlist_chk)

        qlbl = QLabel("🎞️ قائمة التحميل — بيشتغل عليهم واحد واحد")
        qlbl.setObjectName("status")
        card_lay.addWidget(qlbl)

        self.queue_list = QListWidget()
        self.queue_list.setMinimumHeight(140)
        self.queue_list.setToolTip(
            "دبل كليك على أي لينك يتنسخ 🔗 — وكليك يمين بيفتح المنيو")
        self.queue_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.queue_list.customContextMenuRequested.connect(self.show_queue_menu)
        self.queue_list.itemDoubleClicked.connect(self.copy_link_of)
        card_lay.addWidget(self.queue_list, 1)

        qbtns = QHBoxLayout()
        # ── v1.2.0: زرار النسخ الجديد ──
        # حدد أي لينك من القائمة ودوس هنا — يتنسخ للحافظة
        self.copy_btn = QPushButton("🔗 نسخ اللينك")
        self.copy_btn.setToolTip(
            "حدد لينك من القائمة ودوس هنا عشان يتنسخ\n"
            "(يفيدك لو التحميل فشل وعايز تحتفظ باللينك)")
        self.remove_btn = QPushButton("🗑️ حذف اللينك")
        self.clear_btn = QPushButton("🧹 تنظيف القائمة")
        qbtns.addWidget(self.copy_btn)
        qbtns.addWidget(self.remove_btn)
        qbtns.addWidget(self.clear_btn)
        qbtns.addStretch()
        card_lay.addLayout(qbtns)

        self.folder_lbl = QLabel()
        self.folder_lbl.setObjectName("status")
        card_lay.addWidget(self.folder_lbl)

        self.bar = QProgressBar()
        self.bar.setTextVisible(True)

        # ── v1.3.0: شريط التحميل + زرار الإيقاف جنب بعض ──
        bar_row = QHBoxLayout()
        bar_row.setSpacing(8)
        bar_row.addWidget(self.bar, 1)
        self.stop_btn = QPushButton("⏹ إيقاف")
        self.stop_btn.setObjectName("stop")
        self.stop_btn.setMinimumHeight(34)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setToolTip(
            "يوقّف التحميل الحالي — اللينك بيفضل في القائمة\n"
            "ولو ضفته تاني بيكمّل من مكان ما وصل (.part)")
        bar_row.addWidget(self.stop_btn)
        card_lay.addLayout(bar_row)

        # ── v1.3.0: بروجريس قائمة التشغيل — بيظهر بس لما الرابط يكون playlist ──
        self.pl_label = QLabel()
        self.pl_label.setObjectName("pl")
        self.pl_label.setToolTip(
            "لما تنزّل playlist، الرقم هنا بيقولك اتحمّل كام فيديو "
            "من الإجمالي، والشريط فوق بيمثّل التقدم الكلي للقائمة")
        self.pl_label.setVisible(False)
        card_lay.addWidget(self.pl_label)

        self.status = QLabel("جاهز — حط لينك وابدأ 🙂")
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        card_lay.addWidget(self.status)

        row2 = QHBoxLayout()
        self.open_file_btn = QPushButton("📂 افتح الملف")
        self.open_file_btn.setMinimumHeight(44)
        self.open_file_btn.setEnabled(False)
        self.open_btn = QPushButton("📁 افتح الفولدر")
        self.open_btn.setMinimumHeight(44)
        row2.addWidget(self.open_file_btn, 1)
        row2.addWidget(self.open_btn)
        card_lay.addLayout(row2)

        root.addWidget(card, 1)

        footer = QLabel(f"Powered by yt-dlp · PySide6 · v{APP_VERSION}")
        footer.setObjectName("footer")
        footer.setAlignment(Qt.AlignCenter)
        root.addWidget(footer)

        dev = QLabel(DEV_CREDIT)
        dev.setObjectName("dev")
        dev.setAlignment(Qt.AlignCenter)
        root.addWidget(dev)

        self.settings = QSettings("ALX", "MediaFetch")
        self.outdir = os.path.join(os.path.expanduser("~"), "Downloads")
        saved_dir = str(self.settings.value("outdir", "") or "")
        if saved_dir and os.path.isdir(saved_dir):
            self.outdir = saved_dir
        self.folder_lbl.setText(f"💾 الحفظ في: {self.outdir}")

        saved_q = str(self.settings.value("quality", "") or "")
        if saved_q:
            idx = self.quality.findText(saved_q)
            if idx >= 0:
                self.quality.setCurrentIndex(idx)

        self.about_btn.clicked.connect(self.show_about)
        self.paste_btn.clicked.connect(self.paste_clipboard)
        self.add_btn.clicked.connect(self.add_to_queue)
        self.url.returnPressed.connect(self.add_to_queue)
        self.folder_btn.clicked.connect(self.pick_folder)
        self.open_btn.clicked.connect(self.open_folder)
        self.open_file_btn.clicked.connect(self.open_file)
        self.stop_btn.clicked.connect(self.stop_current)
        self.copy_btn.clicked.connect(self.copy_selected_link)
        self.remove_btn.clicked.connect(self.remove_selected)
        self.clear_btn.clicked.connect(self.clear_finished)
        self.quality.currentTextChanged.connect(
            lambda v: self.settings.setValue("quality", v))

        self.url.setFocus()

    # ══════════ إدارة القائمة ══════════
    # الليستة self.queue هي مصدر الحقيقة، والـ QListWidget مجرد عرض

    def _item_text(self, d):
        label = d.get("label") or d["url"]
        return f"{STATUS_ICONS[d['status']]}  [{d['quality']}]  {label[:90]}"

    def _queue_stats(self):
        total = len(self.queue)
        done = sum(1 for d in self.queue
                   if d["status"] in ("done", "failed", "stopped"))
        return done, total

    def add_to_queue(self, url=None):
        url = (url or self.url.text()).strip()
        if not url:
            QMessageBox.warning(self, "لحظة", "حط اللينك الأول 🙂")
            return
        if "://" not in url:
            url = "https://" + url

        # منع تكرار نفس اللينك وهو مستني
        for d in self.queue:
            if d["url"] == url and d["status"] == "waiting":
                self.status.setText("اللينك ده موجود في القائمة بالفعل 🙂")
                return

        item = QListWidgetItem()
        d = {"url": url, "quality": self.quality.currentText(),
             "playlist": self.playlist_chk.isChecked(),
             "status": "waiting", "path": "", "label": "", "item": item}
        item.setText(self._item_text(d))
        self.queue_list.addItem(item)
        self.queue.append(d)

        self.url.clear()
        self.url.setFocus()
        self.process_next()

    def process_next(self):
        if self.worker is not None and self.worker.isRunning():
            return
        for d in self.queue:
            if d["status"] == "waiting":
                d["status"] = "downloading"
                d["item"].setText(self._item_text(d))
                self.current = d
                self.status.setStyleSheet("")
                self.bar.setValue(0)
                done, total = self._queue_stats()
                self.status.setText(f"({done + 1}/{total}) بجهّز…")
                # v1.3.0: تصفير بروجريس القائمة القديم قبل عنصر جديد
                self.pl_done, self.pl_total = 0, 0
                self.pl_label.setVisible(False)
                self.pl_label.clear()

                self.worker = Worker(d["url"], d["quality"], self.outdir, d.get("playlist", False))
                self.worker.progress.connect(self.on_prog)
                self.worker.done.connect(self.on_done)
                self.worker.failed.connect(self.on_fail)
                self.worker.stopped.connect(self.on_stopped)
                self.worker.pl_progress.connect(self.on_pl_progress)
                # حزام أمان: done/failed/stopped ممكن توصل لو الواجهة
                # والخيط لسه بيقعّل رسميًا — ساعتها isRunning بترجع True
                # وprocess_next بتفضل الطابور واقف. إشارة finished بتتوصل
                # بعد الخيط يقفل فعلًا فبتضمن إن اللي بعده يبدأ مهما حصل
                self.worker.finished.connect(self.process_next)
                self.worker.start()
                self.stop_btn.setEnabled(True)
                return

    def remove_selected(self):
        row = self.queue_list.currentRow()
        if row < 0:
            return
        item = self.queue_list.item(row)
        d = next((x for x in self.queue if x["item"] is item), None)
        if d and d["status"] == "downloading":
            self.status.setText("ده بيتحمّل دلوقتي — استنى يخلّص 🙂")
            return
        if d:
            self.queue.remove(d)
        self.queue_list.takeItem(row)

    def clear_finished(self):
        for d in list(self.queue):
            if d["status"] in ("done", "failed", "stopped"):
                self.queue_list.takeItem(self.queue_list.row(d["item"]))
                self.queue.remove(d)

    # ══════════ نسخ اللينكات + منيو الكليك اليمين (v1.2.0) ══════════

    def _dict_for_item(self, item):
        return next((x for x in self.queue if x["item"] is item), None)

    def copy_link_of(self, item):
        """ينسخ لينك الصف ده للحافظة + تأكيد بصري مؤقت"""
        d = self._dict_for_item(item)
        if not d:
            return
        QApplication.clipboard().setText(d["url"])
        self.status.setStyleSheet("")
        self.status.setText(f"🔗 اتنسخ ✅ — {d['url']}")
        self.copy_btn.setText("✅ اتنسخ")
        QTimer.singleShot(1500,
                          lambda: self.copy_btn.setText("🔗 نسخ اللينك"))

    def copy_selected_link(self):
        item = self.queue_list.currentItem()
        if item is None:
            self.status.setText("حدد لينك من القائمة الأول 🙂")
            return
        self.copy_link_of(item)

    def show_queue_menu(self, pos):
        item = self.queue_list.itemAt(pos)
        if item is None:
            return
        d = self._dict_for_item(item)
        menu = QMenu(self)
        act_copy = menu.addAction("🔗 نسخ اللينك")
        act_del = (menu.addAction("🗑️ حذف")
                   if d and d["status"] != "downloading" else None)
        chosen = menu.exec(self.queue_list.viewport().mapToGlobal(pos))
        if chosen is act_copy:
            self.copy_link_of(item)
        elif act_del is not None and chosen is act_del:
            self.queue.remove(d)
            self.queue_list.takeItem(self.queue_list.row(item))

    # ══════════ ردود الـ Worker ══════════

    def on_prog(self, pct, txt):
        if self.pl_total >= 2:
            # v1.3.0: الشريط بيمثّل التقدم الكلي للقائمة مش الفيديو الحالي
            overall = int((self.pl_done * 100 + pct) / self.pl_total)
            self.bar.setValue(min(100, overall))
        else:
            self.bar.setValue(pct)
        done, total = self._queue_stats()
        self.status.setText(f"({done + 1}/{total}) {txt}")

    def on_done(self, msg, path):
        if self.current:
            self.current["status"] = "done"
            self.current["path"] = path
            if path:
                self.current["label"] = os.path.basename(path)
            self.current["item"].setText(self._item_text(self.current))
            self.current = None
        if path:
            self.last_file = path
            self.open_file_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.status.setText(msg)
        self.process_next()

    def on_fail(self, msg):
        if self.current:
            self.current["status"] = "failed"
            self.current["item"].setText(self._item_text(self.current))
            self.current = None
        self.stop_btn.setEnabled(False)
        self.status.setStyleSheet("color:#ff6b6b;")
        self.status.setText(
            msg + "\n💡 حدد اللينك الفاشل من القائمة ودوس «نسخ اللينك» لو حابب تحتفظ بيه")
        self.process_next()

    # ── v1.3.0: رد الـ Worker لما المستخدم يوقّف ──
    def on_stopped(self, url):
        if self.current:
            self.current["status"] = "stopped"
            self.current["item"].setText(self._item_text(self.current))
            self.current = None
        self.stop_btn.setEnabled(False)
        self.status.setStyleSheet("")
        self.bar.setValue(0)
        self.status.setText(
            "⏹ اتوقف — اللينك لسه في القائمة: تنسخه بـ «نسخ اللينك» "
            "أو تضيفه تاني بيكمّل من مكان ما وصل")
        self.process_next()

    # ── v1.3.0: عدّاد قائمة التشغيل (خلص كام فيديو من الإجمالي) ──
    def on_pl_progress(self, done_count, total):
        self.pl_done, self.pl_total = done_count, total
        if total < 2:
            return
        self.pl_label.setText(
            f"🎬 قائمة التشغيل: اتحمّل {done_count} من {total} فيديو")
        self.pl_label.setVisible(True)
        if done_count >= total:
            self.bar.setValue(100)

    # ══════════ الأزرار الصغيرة ══════════

    # ── v1.3.0: زرار الإيقاف ──
    def stop_current(self):
        w = self.worker
        if w is None or not w.isRunning():
            self.stop_btn.setEnabled(False)
            return
        w.cancel()
        self.status.setText("بوقّف…")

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
            self.folder_lbl.setText(f"💾 الحفظ في: {self.outdir}")
            self.settings.setValue("outdir", d)

    def open_folder(self):
        if sys.platform == "win32" and hasattr(os, "startfile"):
            os.startfile(self.outdir)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", self.outdir])
        else:
            subprocess.Popen(["xdg-open", self.outdir])

    def open_file(self):
        if not (self.last_file and os.path.exists(self.last_file)):
            QMessageBox.information(
                self, "مفيش ملف",
                "لسه مفيش تحميل خلص — أو الملف اتنقل من مكانه")
            return
        if sys.platform == "win32":
            subprocess.Popen(["explorer", f"/select,{os.path.normpath(self.last_file)}"])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", self.last_file])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(self.last_file)])

    def show_about(self):
        QMessageBox.about(
            self, f"عن {APP_NAME}",
            f"<b>{APP_NAME}</b> — إصدار {APP_VERSION}<br><br>"
            "نزّل فيديوهات وصوتيات من يوتيوب وفيسبوك وإنستجرام وتيك توك وX<br>"
            "(وآلاف المواقع التانية المدعومة من yt-dlp)<br><br>"
            "🛠 Python · PySide6 · yt-dlp<br><br>"
            f"<b>{DEV_CREDIT}</b><br>"
            '<a href="https://yousef.alxfff.com/app-store" style="color:#4f8cff;">yousef.alxfff.com/app-store</a> · '
            '<a href="https://github.com/yousefasamir71" style="color:#4f8cff;">GitHub</a>',
        )

    # ══════════ السحب والإفلات ══════════

    def dragEnterEvent(self, event):
        md = event.mimeData()
        if (md.hasUrls() and md.urls()) or (
                md.hasText() and md.text().strip().lower().startswith("http")):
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

    # ══════════ أمان الإغلاق (v1.2.0) ══════════
    # لو قفلت والتحميل لسه شغّال كان البرنامج بيتجنّن — دلوقتي بيسألك الأول

    def closeEvent(self, event):
        w = self.worker
        if w is not None and w.isRunning():
            r = QMessageBox.question(
                self, "لسه شغّال!",
                "في تحميل لسه شغّال — تقفل برضه؟\n"
                "(انسخ اللينكات اللي محتاجها قبل ما تقفل)",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                event.ignore()
                return
            try:
                # v1.3.0: نقتل عملية yt-dlp الأول عشان ماتفضلش معلّقة
                # في الخلفية بعد ما البرنامج يقفل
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
    