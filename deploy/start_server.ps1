$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
$Stdout = Join-Path $PSScriptRoot 'server.stdout.log'
$Stderr = Join-Path $PSScriptRoot 'server.stderr.log'
$env:PORT = '5003'
$Process = Start-Process -FilePath $Python `
    -ArgumentList (Join-Path $PSScriptRoot 'run_server.py') `
    -WorkingDirectory $ProjectRoot -WindowStyle Hidden `
    -RedirectStandardOutput $Stdout -RedirectStandardError $Stderr `
    -PassThru
Set-Content -LiteralPath (Join-Path $PSScriptRoot 'server.pid') -Value $Process.Id
Write-Output "FocusGuard production server PID=$($Process.Id)"
