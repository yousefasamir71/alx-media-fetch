<p align="center">
  <img src="assets/icon.png" alt="ALX Media Fetch Icon" width="110" height="110" />
</p>

<h1 align="center">ALX Media Fetch</h1>

<p align="center">
  A fast, 100% open-source, privacy-first desktop media downloader powered by <a href="https://github.com/yt-dlp/yt-dlp">yt-dlp</a> and PySide6.<br/>
  Preview thumbnails & real 4K/2K/HD sizes before downloading, run parallel downloads, embed subtitles, trim clips, skip sponsors, and switch Arabic/English or Dark/Light themes live.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Version-2.1.1-3FB950" alt="Version 2.1.1" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/GUI-PySide6-41CD52?logo=qt&logoColor=white" alt="PySide6" />
  <img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="MIT License" />
</p>

## Why ALX Media Fetch?

- **100% Open Source & Zero Tracking**: No ads, no telemetry, no hidden background services — every line of code is open under the MIT license.
- **1,000+ Supported Sites**: Works across YouTube, Facebook, Instagram, TikTok, X, Vimeo, and any site supported by `yt-dlp`.
- **Built in Egypt · Bilingual UI**: Instant live switching between **Arabic (RTL)** and **English (LTR)**, plus **Dark & Light** themes.

## Features (v2.1.1)

- **Rich Visual Queue Cards**: Paste or drag-and-drop any link to preview its **thumbnail, title, channel, duration, and estimated file sizes** per resolution before downloading.
- **Up to 4K (2160p) & Multi-Format Audio**: Automatically detects real available qualities (`4K 2160p`, `2K 1440p`, `1080p`, `720p`, `480p`, `360p`) plus **MP3, M4A, and WAV** audio extraction.
- **Concurrent Downloads (1–3 Parallel Streams)**: Download up to 3 videos simultaneously with per-card progress bars and individual Start/Stop controls.
- **Browser Cookies Auto-Import**: Select `Firefox`, `Chrome`, `Edge`, `Brave`, `Opera`, or `Vivaldi` in Settings for private/age-restricted videos — or use local `*_cookies.txt` files.
- **SponsorBlock Integration**: Optional setting to automatically strip in-video sponsor segments on YouTube.
- **Arabic & English Subtitles**: One-click checkbox to download and embed `.srt` subtitles automatically.
- **Clip / Trim by Timestamp**: Download only a specific time slice (e.g., `01:20` to `03:45`) of long videos.
- **One-Click Engine Update (`yt-dlp`)**: Update `yt-dlp` directly from inside the app whenever platforms change their APIs.
- **Optional Full Playlist Mode**: Toggle playlist downloads on or off with progress tracking.

## Screenshot

<!-- Replace assets/screenshot.png with a fresh screenshot of ALX Media Fetch v2.1.1 before pushing -->
![ALX Media Fetch Screenshot](assets/screenshot.png)

## Download (Windows)

1. Go to the [**Releases**](https://github.com/yousefasamir71/alx-media-fetch/releases) page.
2. Download `ALX_Media_Fetch.exe` from the latest release.
3. Run it directly.

> **First-run note:** To keep the executable lightweight, the standalone Windows build downloads the latest official `yt-dlp.exe` and `ffmpeg.exe` once on first run into `%LOCALAPPDATA%\ALXMediaTools`. Subsequent runs work offline without re-downloading tools.

## Run from Source (Windows / macOS / Linux)

Make sure `ffmpeg` is installed and available on your system `PATH` (or install `static-ffmpeg`), then:

```bash
git clone https://github.com/yousefasamir71/alx-media-fetch.git
cd alx-media-fetch
pip install -r requirements.txt
python alx_media_fetch.py
```

## Build Standalone Executable (Windows)

```bash
pip install pyinstaller
pyinstaller ALX_Media_Fetch.spec
```

The executable will be generated in `dist/ALX_Media_Fetch.exe`.

## Credits & License

- **ALX Media Fetch** is licensed under the [MIT License](LICENSE).
- Powered by [yt-dlp](https://github.com/yt-dlp/yt-dlp) and [FFmpeg](https://ffmpeg.org/).

---

Built in Egypt by [Yousef Ahmed Samir](https://github.com/yousefasamir71) · More free tools at [yousef.alxfff.com/app-store](https://yousef.alxfff.com/app-store)
