$ErrorActionPreference = 'Stop'
$Stdout = Join-Path $PSScriptRoot 'tunnel.stdout.log'
$Stderr = Join-Path $PSScriptRoot 'tunnel.stderr.log'
$Arguments = @(
    '-T',
    '-o', 'StrictHostKeyChecking=no',
    '-o', 'UserKnownHostsFile=NUL',
    '-o', 'LogLevel=ERROR',
    '-o', 'ExitOnForwardFailure=yes',
    '-o', 'ServerAliveInterval=30',
    '-R', '80:127.0.0.1:5003',
    'nokey@localhost.run'
)
$Process = Start-Process -FilePath 'ssh.exe' -ArgumentList $Arguments `
    -WorkingDirectory $PSScriptRoot -WindowStyle Hidden `
    -RedirectStandardOutput $Stdout -RedirectStandardError $Stderr `
    -PassThru
Set-Content -LiteralPath (Join-Path $PSScriptRoot 'tunnel.pid') -Value $Process.Id
Write-Output "Tunnel PID=$($Process.Id)"
