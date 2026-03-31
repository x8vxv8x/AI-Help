param(
  [switch]$IncludeDebug,
  [switch]$RemoveProviderSettings
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Ensure-Directory {
  param([string]$Path)
  if (-not (Test-Path -LiteralPath $Path)) {
    New-Item -ItemType Directory -Path $Path | Out-Null
  }
}

function Clear-DirectoryContents {
  param(
    [string]$Path,
    [string[]]$KeepNames = @()
  )

  Ensure-Directory -Path $Path
  Get-ChildItem -LiteralPath $Path -Force -ErrorAction SilentlyContinue | ForEach-Object {
    if ($KeepNames -contains $_.Name) {
      return
    }
    Remove-Item -LiteralPath $_.FullName -Recurse -Force
  }
}

$runtimeRoot = Join-Path $PSScriptRoot "runtime"
$dataRoot = Join-Path $runtimeRoot "data"
$debugRoot = Join-Path $PSScriptRoot "debug"

Ensure-Directory -Path $runtimeRoot
Ensure-Directory -Path $dataRoot

$dataKeep = @(".gitkeep")
if (-not $RemoveProviderSettings) {
  $dataKeep += "provider_settings.json"
}

Clear-DirectoryContents -Path (Join-Path $dataRoot "tasks")
Clear-DirectoryContents -Path (Join-Path $dataRoot "runs")
Clear-DirectoryContents -Path (Join-Path $dataRoot "intel")
Clear-DirectoryContents -Path (Join-Path $dataRoot "sessions")
Clear-DirectoryContents -Path (Join-Path $dataRoot "approvals")
Clear-DirectoryContents -Path (Join-Path $dataRoot "generated_skills")
Clear-DirectoryContents -Path $dataRoot -KeepNames $dataKeep

Clear-DirectoryContents -Path (Join-Path $runtimeRoot "workspaces") -KeepNames @(".gitkeep")
Clear-DirectoryContents -Path (Join-Path $runtimeRoot "tool_runs") -KeepNames @(".gitkeep")
Clear-DirectoryContents -Path (Join-Path $runtimeRoot "scene_skill_runs") -KeepNames @(".gitkeep")

if ($IncludeDebug) {
  Clear-DirectoryContents -Path $debugRoot -KeepNames @(".gitkeep")
}

Write-Host "Runtime cleanup complete." -ForegroundColor Green
if ($IncludeDebug) {
  Write-Host "Debug outputs were also cleared." -ForegroundColor Yellow
}
if (-not $RemoveProviderSettings) {
  Write-Host "Provider settings were preserved." -ForegroundColor Yellow
}
