# start_all.ps1 — Start all 5 project services in separate PowerShell windows
# Usage: Run from the project root:  .\start_all.ps1

$ROOT = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "`n=== Starting All Services ===" -ForegroundColor Cyan

# 1. Backend (Node.js Express on port 5000)
Write-Host "[1/5] Starting Backend (port 5000)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$ROOT\backend'; npm run dev"

# 2. Frontend (Vite dev server on port 3000)
Write-Host "[2/5] Starting Frontend (port 3000)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$ROOT\frontend'; npm run dev"

Write-Host "[3/5] Starting RAG Service (port 8001)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "
cd '$ROOT\scraper';
.\venv\Scripts\Activate;
python -m rag_service.start
"

# 4. Scraper (APScheduler continuous runner)
Write-Host "[4/5] Starting Scraper..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "
cd '$ROOT\scraper';
.\venv\Scripts\Activate;
python main.py
"
# Give services a moment to bind their ports before ngrok attaches.
Start-Sleep -Seconds 3

# 5. ngrok (exposes frontend, backend, and RAG service publicly)
# Resolve ngrok.exe: prefer PATH, fall back to winget install location.
$NgrokExe = (Get-Command ngrok -ErrorAction SilentlyContinue).Source
if (-not $NgrokExe) {
  $found = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Filter "ngrok.exe" -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($found) { $NgrokExe = $found.FullName }
}
if (-not $NgrokExe) {
  Write-Host "ngrok.exe not found. Install via 'winget install Ngrok.Ngrok' and rerun." -ForegroundColor Red
} else {
  Write-Host "[5/5] Starting ngrok tunnels..." -ForegroundColor Green
  Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$ROOT'; & '$NgrokExe' start --all --config ngrok.yml"
}

Write-Host "`n=== All 5 services launched ===" -ForegroundColor Cyan
Write-Host "  Backend:        http://localhost:5000"
Write-Host "  Frontend:       http://localhost:3000"
Write-Host "  RAG Service:    http://localhost:8001"
Write-Host "  Scraper:        (running in background)"
Write-Host "  ngrok inspect:  http://localhost:4040  (public URLs shown in ngrok window)"
Write-Host "`nClose the individual PowerShell windows to stop each service.`n"
