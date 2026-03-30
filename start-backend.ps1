$candidates = @(
  "python",
  "py -3",
  "C:\Users\Administrator\AppData\Local\Programs\Python\Python314\python.exe",
  "C:\Users\Administrator\AppData\Local\Programs\Python\Python313\python.exe"
)

foreach ($candidate in $candidates) {
  try {
    if ($candidate -like "* *") {
      $parts = $candidate.Split(" ", 2)
      & $parts[0] $parts[1] --version *> $null
      & $parts[0] $parts[1] -m backend.server
      exit $LASTEXITCODE
    } else {
      & $candidate --version *> $null
      & $candidate -m backend.server
      exit $LASTEXITCODE
    }
  } catch {
  }
}

Write-Error "No working Python interpreter was found. Update PATH or edit start-backend.ps1."
