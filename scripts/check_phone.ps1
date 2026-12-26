# Which Settings pages Saarthi opens directly exist on the connected phone.
# Read-only: it only asks Android which screen would open. Nothing is opened or changed.
#   pwsh scripts/check_phone.ps1 [-Serial <adb serial>]
# Exit code: 0 all pages exist, 1 some are missing, 2 the check could not run.
param([string]$Serial = "")

$ErrorActionPreference = "Stop"
$agent = Join-Path $PSScriptRoot "..\backend\app\agent"

# The page names are read from the server code, so this list cannot go out of date.
$sources = @("action_settings.py", "action_text_size.py", "action_brightness.py")
$pattern = '"(android\.settings\.[A-Z_]+|android\.intent\.action\.POWER_USAGE_SUMMARY)"'
$pages = foreach ($file in $sources) {
    $text = Get-Content -Raw -Encoding utf8 (Join-Path $agent $file)
    foreach ($m in [regex]::Matches($text, $pattern)) {
        [pscustomobject]@{ Page = $m.Groups[1].Value; UsedBy = $file }
    }
}
# Where Saarthi goes on when one of the pages above is missing.
$pages = @($pages) + [pscustomobject]@{ Page = "android.settings.SETTINGS"; UsedBy = "fallback" }

if (-not (Get-Command adb -ErrorAction SilentlyContinue)) { Write-Host "adb is not installed or not on PATH."; exit 2 }
$target = if ($Serial) { @("-s", $Serial) } else { @() }

function Read-Phone([string]$Command) {
    $out = & adb @target shell $Command 2>&1
    if ($LASTEXITCODE -ne 0 -and "$out" -match "no devices|unauthorized|offline|more than one|not found") {
        Write-Host "Cannot read the phone: $out"
        exit 2
    }
    return @($out | ForEach-Object { "$_".Trim() } | Where-Object { $_ })
}

$model = Read-Phone "getprop ro.product.model"
$android = Read-Phone "getprop ro.build.version.release"
Write-Host "Phone: $model, Android $android`n"

$missing = 0
$rows = foreach ($p in $pages) {
    $answer = Read-Phone "cmd package resolve-activity --brief -a $($p.Page) -c android.intent.category.DEFAULT"
    $screen = $answer | Where-Object { $_ -match "^[\w.]+/\S+$" } | Select-Object -Last 1
    if (-not $screen) { $missing++ }
    [pscustomobject]@{
        Exists = if ($screen) { "yes" } else { "NO" }
        Page   = $p.Page
        UsedBy = $p.UsedBy
        Opens  = $screen
    }
}
$rows | Format-Table -AutoSize | Out-String -Width 200 | Write-Host

if ($missing) {
    Write-Host "$missing of $($pages.Count) pages are missing. For those, Saarthi opens the main Settings and Gemini finds the way."
    exit 1
}
Write-Host "All $($pages.Count) pages exist."
exit 0
