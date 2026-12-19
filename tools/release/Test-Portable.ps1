param(
    [Parameter(Mandatory=$true)][string]$Fixture,
    [Parameter(Mandatory=$true)][string]$PackageRoot
)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path -LiteralPath $PackageRoot).Path
. "$root/tools/Common.ps1"
$fixturePath = (Resolve-Path -LiteralPath $Fixture).Path
$python = Join-Path $root "python/python.exe"
$bundledAdb = Join-Path $root "platform-tools/adb.exe"
$ffmpeg = Join-Path $root "ffmpeg/bin/ffmpeg.exe"
$system = Join-Path $env:WINDIR "System32"
$env:PATH = "$system;$env:WINDIR;$system\WindowsPowerShell\v1.0"
$env:PYTHONPATH = "C:\not-a-souls-dependency"
if (Get-Command python,ffmpeg,adb -ErrorAction SilentlyContinue) {
    throw "This smoke test requires that no global tool is resolved on the restricted PATH."
}
if ((Resolve-PythonExe "auto") -ne $python) { throw "Missing portable Python" }
foreach ($kind in @("emulator", "usb")) {
    if ((Resolve-AdbPath "auto" -Kind $kind) -ne $bundledAdb) { throw "Wrong ADB resolver for $kind" }
}
& $bundledAdb version
if ($LASTEXITCODE) { throw "ADB executable or its DLLs failed" }
$check = @'
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy
root, fixture, decoder = (Path(p) for p in sys.argv[1:])
assert sys.version_info[:2] == (3, 13)
assert Path(cv2.__file__).is_relative_to(root)
assert Path(numpy.__file__).is_relative_to(root)
s = importlib.util.spec_from_file_location("runner", root / "outputs/mumu-rule-runner.py")
runner = importlib.util.module_from_spec(s)
sys.modules[s.name] = runner
s.loader.exec_module(runner)
assert Path(runner.FFMPEG) == decoder
cases = [
    ([], ["-vf", "fps=3", "-f", "image2pipe", "-vcodec", "png"], "emulator PNG"),
    (["-threads", "1", "-probesize", "32", "-analyzeduration", "0", "-f", "h264"],
     ["-vf", runner.zak_video_filter(3), "-threads", "1", "-f", "rawvideo", "-pix_fmt", "bgr24"], "emulator Zak"),
    (["-threads", "1", "-probesize", "32", "-analyzeduration", "0", "-f", "h264"],
     ["-vf", "fps=3,scale=540:960:flags=area", "-threads", "1", "-f", "rawvideo", "-pix_fmt", "bgr24"], "USB"),
]
for in_opts, out_opts, name in cases:
    raw = subprocess.run(
        [str(decoder), "-loglevel", "error", "-xerror", *in_opts, "-i", "pipe:0", *out_opts, "pipe:1"],
        input=fixture.read_bytes(), check=True, stdout=subprocess.PIPE, timeout=20
    ).stdout
    if name == "emulator PNG":
        assert raw.startswith(b"\x89PNG\r\n\x1a\n") and raw.count(b"\x89PNG\r\n\x1a\n") >= 2
    else:
        expected = (720 * 1280 if name == "emulator Zak" else 540 * 960) * 3
        assert len(raw) >= 2 * expected and len(raw) % expected == 0
    print("PASS", name, len(raw), "bytes")
with tempfile.TemporaryDirectory() as dest:
    from types import SimpleNamespace

    files = runner.decode_frames(SimpleNamespace(analysis_fps=3), fixture, Path(dest))
    assert len(files) >= 2 and files[0].read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    print("PASS file capture fallback", len(files), "frames")
'@
$check | & $python -B - $root $fixturePath $ffmpeg
if ($LASTEXITCODE) { throw "Portable streaming smoke test failed" }
