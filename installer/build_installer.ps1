param(
    [string]$Version = "1.1.0",
    [switch]$Slim,
    [switch]$SkipSelfTest
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) {
    throw "Project venv not found at $Py. Run 'Setup DFlow.bat' first."
}

$IsccCandidates = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
)
$Iscc = $IsccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) {
    throw "Inno Setup 6 (ISCC.exe) not found. Install it from https://jrsoftware.org/isdl.php or via 'winget install JRSoftware.InnoSetup'."
}

Write-Host "=== [1/5] Generating app icon (assets\icon.ico) ===" -ForegroundColor Cyan
& $Py "$PSScriptRoot\make_icon.py"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "=== [2/5] Staging native DLLs (libcactus.dll + tinyasr.dll) ===" -ForegroundColor Cyan
$CactusDstDir = Join-Path $Root "runtime\cactus"
New-Item -ItemType Directory -Force -Path $CactusDstDir | Out-Null
$env:CACTUS_TELEMETRY = "0"
$env:NEEDLE_TELEMETRY = "0"
$CactusDll = & $Py -c "import cactus.agent.runtime as r; print(r._library_path(3))"
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $CactusDll)) {
    throw "Could not locate libcactus.dll ($CactusDll)."
}
Copy-Item -Force $CactusDll (Join-Path $CactusDstDir "libcactus.dll")
Write-Host "  Staged libcactus.dll from $CactusDll"

$TinyAsrDll = Join-Path $Root "runtime\tinyasr\tinyasr.dll"
if (-not (Test-Path $TinyAsrDll)) {
    throw "Missing $TinyAsrDll. Build dkaraush/tinyasr with 'cargo build --release --features c-api' (cdylib) and copy tinyasr.dll there."
}
Write-Host "  Found staged tinyasr.dll ($TinyAsrDll)"

Write-Host "=== [3/5] Building frozen executable with PyInstaller ===" -ForegroundColor Cyan
Remove-Item -Recurse -Force (Join-Path $Root "build"), (Join-Path $Root "dist\DFlow") -ErrorAction SilentlyContinue
& $Py -m PyInstaller --noconfirm --clean "$PSScriptRoot\DFlow.spec"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$ExePath = Join-Path $Root "dist\DFlow\DFlow.exe"
if (-not (Test-Path $ExePath)) {
    throw "PyInstaller did not produce $ExePath"
}

if (-not $SkipSelfTest) {
    Write-Host "=== [4/5] Running strict offline self-test on frozen EXE ===" -ForegroundColor Cyan
    $DistModels = Join-Path $Root "dist\DFlow\models"
    $CreatedJunction = $false
    if (-not (Test-Path $DistModels)) {
        New-Item -ItemType Junction -Path $DistModels -Target (Join-Path $Root "models") | Out-Null
        $CreatedJunction = $true
    }
    try {
        Remove-Item Env:CACTUS_LIB_PATH -ErrorAction SilentlyContinue
        $env:HF_HUB_OFFLINE = "1"
        $env:TRANSFORMERS_OFFLINE = "1"
        $env:HF_HUB_DISABLE_TELEMETRY = "1"
        $env:CACTUS_TELEMETRY = "0"
        $env:NEEDLE_TELEMETRY = "0"
        $env:DO_NOT_TRACK = "1"
        $ReportPath = Join-Path $Root "build\selftest_report.txt"
        New-Item -ItemType Directory -Force -Path (Join-Path $Root "build") | Out-Null
        Remove-Item -Force $ReportPath -ErrorAction SilentlyContinue
        $proc = Start-Process -FilePath $ExePath -ArgumentList "--self-test", "--report=$ReportPath" -Wait -PassThru
        if ($proc.ExitCode -ne 0) {
            throw "Frozen self-test failed with exit code $($proc.ExitCode)."
        }
        if (Test-Path $ReportPath) {
            Get-Content $ReportPath -Encoding UTF8 | ForEach-Object { Write-Host "  $_" -ForegroundColor Green }
        } else {
            throw "Frozen self-test exited 0 but produced no report at $ReportPath"
        }
    } finally {
        if ($CreatedJunction -and (Test-Path $DistModels)) {
            cmd /c rmdir "$DistModels" | Out-Null
        }
    }
} else {
    Write-Host "=== [4/5] Skipping frozen self-test (-SkipSelfTest) ===" -ForegroundColor Yellow
}

Write-Host "=== [5/5] Compiling Inno Setup installer ===" -ForegroundColor Cyan
$IncludeModels = if ($Slim) { "0" } else { "1" }
& $Iscc "/DAppVersion=$Version" "/DINCLUDE_MODELS=$IncludeModels" "$PSScriptRoot\DFlow.iss"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$Suffix = if ($Slim) { "-Slim" } else { "-Offline" }
$OutFile = Join-Path $PSScriptRoot "output\DFlow-Setup-$Version$Suffix.exe"
$SizeMB = [math]::Round((Get-Item $OutFile).Length / 1MB, 1)
Write-Host ""
Write-Host "SUCCESS! Built installer:" -ForegroundColor Green
Write-Host "  $OutFile  ($SizeMB MB)" -ForegroundColor Green
