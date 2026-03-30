try {
  & python --version *> $null
  & python -m backend.server
  exit $LASTEXITCODE
} catch {
}

$fallbacks = @(
  "C:\Users\Administrator\AppData\Local\Programs\Python\Python314\python.exe",
  "C:\Users\Administrator\AppData\Local\Programs\Python\Python313\python.exe"
)

foreach ($pythonPath in $fallbacks) {
  try {
    & $pythonPath --version *> $null
    & $pythonPath -m backend.server
    exit $LASTEXITCODE
  } catch {
  }
}

Write-Error "No working Python interpreter was found. Please confirm that `python` is available or update start-backend.ps1."
