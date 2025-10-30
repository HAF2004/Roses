$env:DEV_MODE='true'
# Ensure SMTP_PASSWORD is empty so server treats SMTP as not configured and stores token_plain
$env:SMTP_PASSWORD=''
if (Test-Path .\venv\Scripts\python.exe) {
    $python = (Resolve-Path .\venv\Scripts\python.exe).Path
} else {
    $python = 'python'
}
Write-Output "Starting uvicorn with DEV_MODE=$($env:DEV_MODE) using $python"
& $python -m uvicorn server:app --host 127.0.0.1 --port 8000
