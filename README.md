<p align="center">
  <img src="assets/icon.png" alt="ALX Media Fetch Icon" width="96" height="96" />
</p>

<h1 align="center">ALX Media Fetch</h1>

<p align="center">
  A clean, Arabic-friendly desktop media downloader powered by <a href="https://github.com/yt-dlp/yt-dlp">yt-dlp</a> and PySide6.<br/>
  Queue downloads, drag-and-drop URLs, toggle full playlist downloads, and stop cleanly anytime.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/GUI-PySide6-41CD52?logo=qt&logoColor=white" alt="PySide6" />
  <img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="MIT License" />
</p>

## Features

- **Queue-based downloads**: Add multiple URLs via paste, Enter, or drag-and-drop — downloads run sequentially in a background `QThread` with live speed and progress.
- **Quality & audio presets**: Quick selection for `1080p`, `720p`, `480p` (MP4), or **Audio Only (MP3)**.
- **Optional Playlist mode**: Toggle the playlist checkbox to download full playlists with an overall progress counter, or keep it off to grab single videos cleanly.
- **Clean cancellation & resume**: Stops `yt-dlp` and its child `ffmpeg` process tree cleanly without leaving zombie processes; re-adding a stopped link resumes from the `.part` file.
- **Optional per-site cookies**: Automatically detects local cookie files (`yt_cookies.txt`, `fb_cookies.txt`, `ig_cookies.txt`, `tiktok_cookies.txt`, `x_cookies.txt`) placed next to the app if you need to download private or age-restricted media.
- **Remembers preferences**: Saves your preferred output folder and quality preset automatically via `QSettings`.

## Screenshot

<!-- Replace assets/screenshot.png with a fresh screenshot of ALX Media Fetch before pushing -->
![ALX Media Fetch Screenshot](assets/screenshot.png)

## Download (Windows)

1. Go to the [**Releases**](https://github.com/yousefasamir71/alx-media-fetch/releases) page.
2. Download `ALX_Media_Fetch.exe` from the latest release.
3. Run it directly.

> **First-run note:** To keep the executable lightweight, the standalone Windows build automatically downloads the latest official `yt-dlp.exe` and `ffmpeg.exe` once on first run into `%LOCALAPPDATA%\ALXMediaTools`. Subsequent runs work offline without re-downloading tools.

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

## Optional: Using Cookies for Private / Age-Restricted Links

If a site requires login, export cookies in Netscape format and place the file next to the app using the matching name:

- YouTube: `yt_cookies.txt`
- Facebook: `fb_cookies.txt`
- Instagram: `ig_cookies.txt`
- TikTok: `tiktok_cookies.txt`
- X (Twitter): `x_cookies.txt`

> **Security warning:** Never share or commit your `*_cookies.txt` files — they contain active session credentials. They are excluded by default in `.gitignore`.

## Credits & License

- **ALX Media Fetch** is licensed under the [MIT License](LICENSE).
- Powered by [yt-dlp](https://github.com/yt-dlp/yt-dlp) and [FFmpeg](https://ffmpeg.org/).

---

Built by [Yousef Ahmed Samir](https://github.com/yousefasamir71) · More free tools at [yousef.alxfff.com/app-store](https://yousef.alxfff.com/app-store)
