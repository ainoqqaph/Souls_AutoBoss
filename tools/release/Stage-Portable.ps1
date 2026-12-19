param(
    [Parameter(Mandatory=$true)][string]$InputDirectory,
    [Parameter(Mandatory=$true)][string]$PythonDependencies,
    [Parameter(Mandatory=$true)][string]$Destination
)
$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
Add-Type -AssemblyName System.IO.Compression.FileSystem

$inputs = (Resolve-Path -LiteralPath $InputDirectory).Path
$deps = (Resolve-Path -LiteralPath $PythonDependencies).Path
$source = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "../..")).Path
$dest = [IO.Path]::GetFullPath($Destination)
if (Test-Path -LiteralPath $dest) { throw "Choose a new destination: $dest" }

$archives = @{
    "python.zip" = "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38"
    "adb.zip" = "4fe305812db074cea32903a489d061eb4454cbc90a49e8fea677f4b7af764918"
    "ffmpeg-8.1.4.tar.xz" = "8155bdaf6640bfcec206d543a152832d1737a225eb64edf7d9e4f912f0f04bac"
    "zlib-1.4.tar.gz" = "02dd159783677a749c04adbdd02b55b8a2bcc7e054f51b76b549199a916ad584"
}
foreach ($item in $archives.GetEnumerator()) {
    if ((Get-FileHash -LiteralPath (Join-Path $inputs $item.Key)).Hash -ne $item.Value) {
        throw "Dependency checksum mismatch: $($item.Key)"
    }
}

$root = Join-Path $dest "mumu-auto-runner-app/mumu-auto-runner"
New-Item -Type Directory -Path $root -Force | Out-Null
# Use tracked files only. This excludes local game logs and saved device IDs.
$files = @(git -C $source ls-files -c)
if ($LASTEXITCODE) { throw "Cannot list source files" }
$files += "THIRD-PARTY.md"
foreach ($path in ($files | Sort-Object -Unique)) {
    if ($path -like ".*" -or $path -like "tools/release/*") { continue }
    $target = Join-Path $root $path
    New-Item -Type Directory -Path (Split-Path $target) -Force | Out-Null
    [IO.File]::Copy((Join-Path $source $path), $target)
}
foreach ($doc in @("README.md", "README.en.md", "GUIDE.md", "AI-USER-GUIDE.md", "README-OTHER-PC.txt", "COPYRIGHT.txt", "THIRD-PARTY.md")) {
    [IO.File]::Copy((Join-Path $root $doc), (Join-Path $dest $doc))
}
Copy-Item -LiteralPath (Join-Path $root "docs") -Destination $dest -Recurse
$wheelRoot = Join-Path $root "work/python_deps"
New-Item -Type Directory -Path $wheelRoot -Force | Out-Null
foreach ($item in Get-ChildItem -LiteralPath $deps) {
    if ($item.Name -notmatch '^(cv2|numpy|numpy\.libs|numpy-2\.5\.0\.dist-info|opencv_python_headless-5\.0\.0\.93\.dist-info)$') { continue }
    if (!$item.PSIsContainer) { throw "Unexpected wheel component: $($item.Name)" }
    foreach ($file in Get-ChildItem -LiteralPath $item.FullName -File -Recurse) {
        if ($file.Extension -eq ".pyc" -or $file.Name -like "opencv_videoio_ffmpeg*.dll") { continue }
        $target = Join-Path $wheelRoot ($file.FullName.Substring($deps.Length + 1))
        New-Item -Type Directory -Path (Split-Path $target) -Force | Out-Null
        [IO.File]::Copy($file.FullName, $target)
    }
}

$pyDir = Join-Path $root "python"
[IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $inputs "python.zip"), $pyDir)
# The embedded interpreter ignores PYTHONPATH. Use its isolated relative search path.
[IO.File]::WriteAllLines((Join-Path $pyDir "python313._pth"),
    @("python313.zip", ".", "../outputs", "../work/python_deps"), [Text.Encoding]::ASCII)

$adbDir = Join-Path $root "platform-tools"
New-Item -Type Directory -Path $adbDir | Out-Null
$adbZip = [IO.Compression.ZipFile]::OpenRead((Join-Path $inputs "adb.zip"))
try {
    foreach ($name in @("adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll", "libwinpthread-1.dll", "NOTICE.txt", "source.properties")) {
        $entry = $adbZip.GetEntry("platform-tools/$name")
        if (!$entry) { throw "ADB archive missing $name" }
        [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, (Join-Path $adbDir $name))
    }
} finally { $adbZip.Dispose() }

$ffRoot = Join-Path $root "ffmpeg"
$ffDir = Join-Path $ffRoot "bin"
$ffBuild = Join-Path $inputs "linux-output"
New-Item -Type Directory -Path $ffDir -Force | Out-Null
[IO.File]::Copy((Join-Path $ffBuild "ffmpeg.exe"), (Join-Path $ffDir "ffmpeg.exe"))
[IO.File]::Copy((Join-Path $ffBuild "COPYING.LGPLv2.1"), (Join-Path $ffRoot "COPYING.LGPLv2.1"))
[IO.File]::Copy((Join-Path $ffBuild "LICENSE-zlib.txt"), (Join-Path $ffRoot "LICENSE-zlib.txt"))

$csc = Join-Path $env:WINDIR "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
& $csc /nologo /target:winexe /platform:x64 /optimize /reference:System.Windows.Forms.dll "/out:$dest/SoulsAutoRunner.exe" (Join-Path $PSScriptRoot "PortableLauncher.cs")
if ($LASTEXITCODE) { throw "Launcher compilation failed" }
Write-Output $dest
