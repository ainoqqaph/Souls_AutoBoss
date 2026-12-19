# Third-party components

The author's copyright notice covers Souls_AutoBoss, not the third-party
components below. Their individual licenses and notices apply separately.

- **CPython 3.13.17 (Windows x64 embeddable)**: [official Python archive](https://www.python.org/downloads/release/python-31317/).
  See `python/LICENSE.txt` for the PSF and bundled component notices.
  The only packaging change is adding the relative application and wheel directories to
  `python313._pth`.
- **FFmpeg 8.1.4 (LGPL 2.1 or later)**: a standalone executable built from
  unmodified [FFmpeg release source](https://ffmpeg.org/releases/ffmpeg-8.1.4.tar.xz),
  with [zlib 1.4](https://zlib.net/) for PNG output, without external codec
  libraries, GPL components or nonfree components.
  The same GitHub Release supplies the [corresponding source archive](https://github.com/ainoqqaph/Souls_AutoBoss/releases/download/v1.0.0/Souls_AutoBoss-FFmpeg-8.1.4-Source.zip),
  including the exact source, build script and configuration.
  See `ffmpeg/COPYING.LGPLv2.1` and `ffmpeg/LICENSE-zlib.txt`. The application communicates with FFmpeg
  through standard input/output; the binary can be replaced independently.
- **Android Debug Bridge (ADB)**: the ADB executable and required Windows
  DLLs from [Android Platform-Tools 37.0.0](https://dl.google.com/android/repository/platform-tools_r37.0.0-win.zip).
  See `platform-tools/NOTICE.txt` and the
  [AOSP ADB](https://android.googlesource.com/platform/packages/modules/adb/)
  and [Windows USB API](https://android.googlesource.com/platform/development/+/refs/heads/main/host/windows/usb/)
  sources. Unrelated SDK tools and USB drivers are not included.
- **NumPy 2.5.0 and OpenCV Python Headless 5.0.0.93**: see the licenses in
  `work/python_deps`, including the wheel notices and bundled-library notices.
  The optional OpenCV FFmpeg video I/O plugin is not distributed; video is
  decoded by the standalone FFmpeg above.
