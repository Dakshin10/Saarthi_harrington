# Saarthi on the phone with Sico on this computer. Sico looks at every screen; Gemini only names the
# usual way through an app, once per task, from the words of the request (never a picture, and never
# a request to write, call or pay). It needs GEMINI_API_KEY in backend\.env. -NoGemini: Sico alone.
#   powershell -ExecutionPolicy Bypass -File scripts\sico_phone.ps1
# Leave this window open while testing. Ctrl+C stops the server.
param([int]$Port = 8041, [switch]$NoGemini)

$root = Split-Path $PSScriptRoot -Parent
$backend = Join-Path $root "backend"
$python = Join-Path $backend ".venv\Scripts\python.exe"
$adb = Join-Path $env:LOCALAPPDATA "Android\Sdk\platform-tools\adb.exe"
$run = Join-Path $root ("debug_runs\sico_" + (Get-Date -Format "yyyyMMdd_HHmmss"))

function Test-Sico {
    try { (Invoke-WebRequest "http://127.0.0.1:8080/health" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 }
    catch { $false }
}

if (-not (Test-Path $python)) { Write-Host "Missing: $python"; exit 1 }
if (-not (Test-Path $adb)) { Write-Host "Missing: $adb"; exit 1 }
if (-not (Test-Sico)) {
    Write-Host "Starting Sico in its own window ..."
    Start-Process "llama-server" -ArgumentList "-hf Xylolabs/Sico-GUI-4B-GGUF:Q4_K_M --jinja"
    for ($i = 0; $i -lt 90 -and -not (Test-Sico); $i++) { Start-Sleep -Seconds 2 }
    if (-not (Test-Sico)) { Write-Host "Sico did not start. Look at its window."; exit 1 }
}

New-Item -ItemType Directory -Force $run | Out-Null
$settings = @{
    LLM_PROVIDER = "sico"; SICO_ADB_PATH = $adb
    SICO_PLANNER = $(if ($NoGemini) { "off" } else { "gemini" })
    SICO_ROUTES_PATH = "$root\debug_runs\sico_routes.json"
    SAARTHI_MOCK = "false"; VISION_CLOUD_ENABLED = "false"
    AI_ROUTING_POLICY = "off"; AI_COMPACT_PROMPT = "false"
    AI_MILESTONES_ENABLED = "false"; AI_HEDGING_ENABLED = "false"
    REDIS_ENABLED = "false"; APP_ENV = "development"
    JWT_SECRET = "local-development-only-placeholder"
    # One database for all starts: a new one would not know the phone, and refuse it.
    DATABASE_URL = "sqlite+aiosqlite:///" + ($root -replace "\\", "/") + "/debug_runs/sico_phone.db"
    DEBUG_TRACE_DIR = "$run\trace"; LOCAL_MODEL_LOG_PATH = "$run\steps.jsonl"
    # Longer only for this test on a laptop. The app gives up after 25 s.
    ACTION_STEP_TIMEOUT_SECONDS = "23"; ACTION_UNDERSTAND_TIMEOUT_SECONDS = "7"
    REQUEST_BUDGET_SECONDS = "24"
}
foreach ($name in $settings.Keys) { Set-Item "env:$name" $settings[$name] }

Push-Location $backend
try {
    & $python "..\scripts\sico_check.py"
    if ($LASTEXITCODE -ne 0) { exit 1 }
    & $adb reverse "tcp:$Port" "tcp:$Port" | Out-Null
    if ($LASTEXITCODE -ne 0) { Write-Host "adb reverse failed. Reconnect the cable."; exit 1 }
    Write-Host "Ready. Open Saarthi Dev and type a request. The log is in $run"
    & $python -m uvicorn app.main:app --host 127.0.0.1 --port $Port
} finally { Pop-Location }
