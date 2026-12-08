# Starts the growth dashboard on port 8513 if it is not already up.
#
# Safe to run as often as you like. If the dashboard is already
# listening, this does nothing and exits 0, so the morning run can
# call it every day without ever killing a window you have open.
#
# The dashboard is launched detached, so it keeps running after the
# session that started it has gone.
#
# :requirement: URS-54.3 - The dashboard is available every morning.

$ErrorActionPreference = 'Stop'

$Port = 8513
$Root = Split-Path -Parent $PSScriptRoot
$LogDir = Join-Path $Root 'growth\state'
$OutLog = Join-Path $LogDir 'dashboard.out.log'
$ErrLog = Join-Path $LogDir 'dashboard.err.log'

$listening = Get-NetTCPConnection -LocalPort $Port -State Listen `
    -ErrorAction SilentlyContinue
if ($null -ne $listening) {
    Write-Output "Dashboard already running on port $Port. Nothing to do."
    exit 0
}

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir | Out-Null
}

$params = @(
    '-m', 'streamlit', 'run', 'growth/dashboard.py',
    '--server.port', "$Port",
    '--server.headless', 'true',
    '--browser.gatherUsageStats', 'false'
)

Start-Process -FilePath 'python' `
    -ArgumentList $params `
    -WorkingDirectory $Root `
    -WindowStyle Hidden `
    -RedirectStandardOutput $OutLog `
    -RedirectStandardError $ErrLog

# Streamlit needs a moment to bind. Confirm rather than assume.
for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Milliseconds 500
    $up = Get-NetTCPConnection -LocalPort $Port -State Listen `
        -ErrorAction SilentlyContinue
    if ($null -ne $up) {
        Write-Output "Dashboard started on http://localhost:$Port"
        exit 0
    }
}

Write-Output "Dashboard did not come up within 10s. See $ErrLog"
exit 1
