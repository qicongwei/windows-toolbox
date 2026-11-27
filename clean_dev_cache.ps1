<#
.SYNOPSIS
    清理开发环境缓存，回收 pip / conda 安装产生的磁盘残留。

.DESCRIPTION
    安装或卸载大型 Python / AI 项目后运行。处理三类垃圾：
      1. caches\temp 下的 pip-unpack-* 等临时解包目录（纯垃圾，不自动清理）
      2. pip 的 http 缓存（加速重装用，永不过期）
      3. conda 的 pkgs 缓存

.PARAMETER Deep
    深度清理：额外清空 pip 缓存并执行 conda clean --all。
    不加此参数时只清 temp 垃圾，纯收益、无副作用。

.PARAMETER DryRun
    只预览，不实际删除。

.EXAMPLE
    .\clean_dev_cache.ps1
    默认模式，仅清理临时目录。

.EXAMPLE
    .\clean_dev_cache.ps1 -Deep
    深度清理，连 pip 缓存和 conda pkgs 一起清。
#>
param(
    [switch]$Deep,
    [switch]$DryRun,
    # 开发运行时根目录：留空时依次取环境变量 DEV_RUNTIME_ROOT、D:\40_Runtime
    [string]$RuntimeRoot = ""
)

$ErrorActionPreference = 'SilentlyContinue'

if (-not $RuntimeRoot) {
    if ($env:DEV_RUNTIME_ROOT) { $RuntimeRoot = $env:DEV_RUNTIME_ROOT }
    else { $RuntimeRoot = 'D:\40_Runtime' }
}
# 自动探测 conda 安装位置：优先 anaconda3，其次 miniconda3
$CondaRoot = Join-Path $RuntimeRoot 'anaconda3'
if (-not (Test-Path $CondaRoot)) { $CondaRoot = Join-Path $RuntimeRoot 'miniconda3' }

$TempRoot  = Join-Path $RuntimeRoot 'caches\temp'
$PipCache  = Join-Path $RuntimeRoot 'caches\pip'
$CondaPkgs = Join-Path $CondaRoot   'pkgs'
$Python    = Join-Path $CondaRoot   'python.exe'
$Conda     = Join-Path $CondaRoot   'Scripts\conda.exe'

function Get-FreeGB {
    $letter = (Split-Path -Qualifier $RuntimeRoot).TrimEnd(':')
    $d = Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Name -eq $letter }
    if ($d) { return [math]::Round($d.Free / 1GB, 2) } else { return 0 }
}

function Get-DirMB($path) {
    if (-not (Test-Path $path)) { return 0 }
    $s = (Get-ChildItem $path -Recurse -File -Force -ErrorAction SilentlyContinue |
          Measure-Object Length -Sum).Sum
    if ($s) { return [math]::Round($s / 1MB, 1) } else { return 0 }
}

$freeBefore = Get-FreeGB

Write-Host ''
Write-Host '====================================================' -ForegroundColor Cyan
Write-Host ("  清理前 D 盘可用: {0} GB" -f $freeBefore) -ForegroundColor Cyan
Write-Host '====================================================' -ForegroundColor Cyan
if ($DryRun) { Write-Host '  [DryRun] 仅预览，不会实际删除' -ForegroundColor Yellow }
Write-Host ''

# ---------- 1. pip 临时解包目录 ----------
$patterns = @(
    'pip-unpack-*', 'pip-install-*', 'pip-build-*', 'pip-ephem-*',
    'pip-metadata-*', 'pip-modern-metadata-*', 'pip-build-tracker-*', 'pip-download-*'
)
$targets = @()
foreach ($p in $patterns) {
    $targets += Get-ChildItem $TempRoot -Directory -Force -Filter $p -ErrorAction SilentlyContinue
}

$tempBefore = Get-DirMB $TempRoot
Write-Host ("[1/3] pip 临时目录: {0} 个" -f $targets.Count)
Write-Host ("      temp 当前占用: {0} MB" -f $tempBefore)

if (-not $DryRun -and $targets.Count -gt 0) {
    $busy = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
            Where-Object { $_.CommandLine -like '*pip*' }
    if ($busy) {
        Write-Host '      检测到 pip 正在运行，跳过删除' -ForegroundColor Yellow
    } else {
        $ok = 0; $skip = 0
        foreach ($t in $targets) {
            try { [System.IO.Directory]::Delete($t.FullName, $true); $ok++ }
            catch { $skip++ }
        }
        Write-Host ("      已删除 {0} 个，跳过 {1} 个（占用中）" -f $ok, $skip) -ForegroundColor Green
    }
}

$tempAfter = Get-DirMB $TempRoot
Write-Host ("      temp 清理后: {0} MB，释放 {1} GB" -f $tempAfter, [math]::Round(($tempBefore - $tempAfter) / 1024, 2)) -ForegroundColor Green

# ---------- 2. pip 缓存 ----------
$pipMB = Get-DirMB $PipCache
Write-Host ''
Write-Host ("[2/3] pip http 缓存: {0} MB" -f $pipMB)
if ($Deep) {
    if ($DryRun) {
        Write-Host '      [DryRun] 将执行 pip cache purge' -ForegroundColor Yellow
    } else {
        & $Python -m pip cache purge 2>$null | Out-Null
        $pipMB2 = Get-DirMB $PipCache
        Write-Host ("      已清空，现为 {0} MB" -f $pipMB2) -ForegroundColor Green
    }
} else {
    Write-Host '      保留（加 -Deep 或运行 清理开发缓存.bat deep 才会清空）' -ForegroundColor DarkGray
}

# ---------- 3. conda pkgs ----------
$pkgMB = Get-DirMB $CondaPkgs
Write-Host ''
Write-Host ("[3/3] conda pkgs 缓存: {0} MB" -f $pkgMB)
if ($Deep) {
    if ($DryRun) {
        Write-Host '      [DryRun] 将执行 conda clean --all' -ForegroundColor Yellow
    } else {
        & $Conda clean --all -y 2>$null | Out-Null
        $pkgMB2 = Get-DirMB $CondaPkgs
        Write-Host ("      已清理，现为 {0} MB" -f $pkgMB2) -ForegroundColor Green
    }
} else {
    Write-Host '      保留（加 -Deep 才会清理）' -ForegroundColor DarkGray
}

# ---------- 汇总 ----------
Start-Sleep -Milliseconds 600
$freeAfter = Get-FreeGB
Write-Host ''
Write-Host '====================================================' -ForegroundColor Cyan
Write-Host ("  清理后 D 盘可用: {0} GB" -f $freeAfter) -ForegroundColor Cyan
Write-Host ("  本次释放: {0} GB" -f [math]::Round($freeAfter - $freeBefore, 2)) -ForegroundColor Green
Write-Host '====================================================' -ForegroundColor Cyan
Write-Host ''
