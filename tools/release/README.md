# Build the portable v1.0.0 archive

Use Linux with MinGW-w64 and a native C compiler for FFmpeg. Stage the
release on Windows x64 with Windows PowerShell and a .NET Framework C# compiler.

1. Download the [Python 3.13.17 Windows x64 embeddable ZIP](https://www.python.org/downloads/release/python-31317/)
   as `python.zip` and [Platform-Tools 37.0.0 for Windows](https://dl.google.com/android/repository/platform-tools_r37.0.0-win.zip)
   as `adb.zip` in a clean input directory. Verify the digests in `Stage-Portable.ps1`.
2. In the same directory, download and extract [FFmpeg 8.1.4 source](https://ffmpeg.org/releases/ffmpeg-8.1.4.tar.xz)
   and [zlib 1.4 source](https://zlib.net/zlib-1.4.tar.gz). On Linux, run
   `Build-FFmpeg.sh` from the FFmpeg source tree. Copy `ffmpeg.exe`, the
   generated `config.h` and `ffbuild/config.mak`, `COPYING.LGPLv2.1` and
   the zlib `LICENSE` (named `LICENSE-zlib.txt`) to `linux-output` in the
   Windows input directory. Do not run Windows configure probes.
3. Supply a wheel directory built from `requirements.txt` with Windows
   CPython 3.13 x64. Run `Stage-Portable.ps1 -InputDirectory ... -PythonDependencies ... -Destination ...`.
4. Archive the untouched stage. From a separate extracted test copy, run
   `tools/Self-Test.ps1` with no external Python, FFmpeg or ADB on PATH.
   Run `Test-Portable.ps1 -PackageRoot ... -Fixture ...` with the inner
   package directory and a synthetic 540 x 960 raw H.264 stream.
5. Publish `Souls_AutoBoss-Windows-Portable.zip` and a corresponding
   `Souls_AutoBoss-FFmpeg-8.1.4-Source.zip` containing both original source
   tarballs, the build script and its generated configuration. Keep the
   legacy ZIP and the original v1.0.0 tag unchanged.
