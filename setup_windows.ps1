$ErrorActionPreference = "Stop"

Write-Host "== KINETONE setup ==" -ForegroundColor Cyan
if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python launcher not found. Install Python 3.11 or 3.12 (64-bit), then rerun this script."
}

$pythonVersionFlag = "-3.11"
& py $pythonVersionFlag --version *> $null
if ($LASTEXITCODE -ne 0) {
    $pythonVersionFlag = "-3.12"
    & py $pythonVersionFlag --version *> $null
}
if ($LASTEXITCODE -ne 0) {
    throw "Python 3.11 or 3.12 (64-bit) was not found. Install one, then rerun this script."
}

& py $pythonVersionFlag -m venv .venv
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    throw "Virtual environment creation failed. Confirm Python is installed correctly." 
}

& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe scripts\download_models.py
& .\.venv\Scripts\python.exe scripts\doctor.py

Write-Host "`nSetup complete. Launch with: .\.venv\Scripts\python.exe -m kinetone" -ForegroundColor Green
