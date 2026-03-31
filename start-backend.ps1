param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Test-PythonInterpreter {
  param([string]$PythonPath)

  try {
    & $PythonPath --version *> $null
    return $true
  } catch {
    return $false
  }
}

function Get-PythonCandidates {
  $items = @()
  $command = Get-Command python -ErrorAction SilentlyContinue
  if ($command -and $command.Source) {
    $items += $command.Source
  }
  $items += @(
    "C:\Users\Administrator\AppData\Local\Programs\Python\Python314\python.exe",
    "C:\Users\Administrator\AppData\Local\Programs\Python\Python313\python.exe"
  )
  return $items | Where-Object { $_ } | Select-Object -Unique
}

function Test-PortInUse {
  param([int]$Port)

  try {
    $connection = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction Stop | Select-Object -First 1
    return $null -ne $connection
  } catch {
    return $false
  }
}

function Test-BackendReady {
  param([string]$Url)

  try {
    $response = Invoke-RestMethod -Uri $Url -TimeoutSec 2
    return $null -ne $response
  } catch {
    return $false
  }
}

function Ensure-DebugDirectory {
  $debugDir = Join-Path $PSScriptRoot "debug"
  if (-not (Test-Path -LiteralPath $debugDir)) {
    New-Item -ItemType Directory -Path $debugDir | Out-Null
  }
  return $debugDir
}

function New-StartupLogPath {
  param(
    [string]$DebugDir,
    [string]$Prefix
  )

  $stamp = Get-Date -Format "yyyyMMdd-HHmmss-fff"
  return Join-Path $DebugDir "$Prefix-$stamp.log"
}

$workingPython = $null
foreach ($pythonPath in Get-PythonCandidates) {
  if (Test-PythonInterpreter -PythonPath $pythonPath) {
    $workingPython = $pythonPath
    break
  }
}

if (-not $workingPython) {
  throw "No working Python interpreter was found. Please confirm that `python` is available or update start-backend.ps1."
}

Write-Host "Using Python: $workingPython" -ForegroundColor Cyan

$backendHealthUrl = "http://127.0.0.1:8000/api/health"
if (Test-BackendReady -Url $backendHealthUrl) {
  Write-Host "AI-Help backend is already running at $backendHealthUrl. Reusing the existing process." -ForegroundColor Green
  exit 0
}

if (Test-PortInUse -Port 8000) {
  Write-Warning "Port 8000 is already in use. If AI-Help fails to start, stop the existing process or change config/app.toml."
}

$debugDir = Ensure-DebugDirectory
$logPath = New-StartupLogPath -DebugDir $debugDir -Prefix "start-backend"
"`n==== $(Get-Date -Format s) start-backend ====" | Out-File -FilePath $logPath -Encoding utf8 -Append
Write-Host "Backend log: $logPath" -ForegroundColor DarkGray

try {
  & $workingPython -m backend.server 2>&1 | Tee-Object -FilePath $logPath -Append
  $exitCode = $LASTEXITCODE
  if ($exitCode -ne 0) {
    throw "AI-Help backend exited with code $exitCode. Full output was written to $logPath"
  }
  exit 0
} catch {
  $message = $_.Exception.Message
  Write-Error $message
  Write-Host "Backend startup failed. See log: $logPath" -ForegroundColor Red
  throw
}
