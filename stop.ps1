<#
.SYNOPSIS
  Stops the AI SMART BUS frontend and backend started by start.ps1.

.DESCRIPTION
  Only processes recorded by start.ps1 in logs\.devstack.json are stopped, and
  only when their PID and start time still match (a reused PID is never
  touched). Child processes (venv launcher -> python, node -> esbuild) are
  stopped with their parent. PostgreSQL and every other process are left alone.
  Nothing is killed by port number.
#>
[CmdletBinding()]
param(
    # Used by start.ps1 when it cleans up; prints less.
    [switch]$Quiet
)

$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$StateFile = Join-Path $Root 'logs\.devstack.json'

function Write-Info([string]$Message) { if (-not $Quiet) { Write-Host $Message } }

function Get-ProcessStartTicks([int]$ProcessId) {
    try { return (Get-Process -Id $ProcessId -ErrorAction Stop).StartTime.ToUniversalTime().Ticks } catch { return $null }
}

# A recorded process is "ours" only if the PID is alive and started at the recorded time.
function Test-OwnProcess($Entry) {
    $ticks = Get-ProcessStartTicks $Entry.pid
    if ($null -eq $ticks) { return $false }
    return [math]::Abs($ticks - [long]$Entry.startTicks) -lt 20000000  # 2 s tolerance
}

function Get-Descendants([int]$ParentId) {
    $all = @(Get-CimInstance Win32_Process -Property ProcessId, ParentProcessId)
    $result = New-Object System.Collections.Generic.List[int]
    $queue = New-Object System.Collections.Generic.Queue[int]
    $queue.Enqueue($ParentId)
    while ($queue.Count -gt 0) {
        $current = $queue.Dequeue()
        foreach ($p in $all) {
            if ($p.ParentProcessId -eq $current -and $p.ProcessId -ne $ParentId -and -not $result.Contains([int]$p.ProcessId)) {
                $result.Add([int]$p.ProcessId); $queue.Enqueue([int]$p.ProcessId)
            }
        }
    }
    return $result
}

function Stop-Tree($Entry) {
    $stopped = 0
    $targets = New-Object System.Collections.Generic.List[int]
    if (Test-OwnProcess $Entry) {
        # Children first, then the root, so nothing is re-parented and left behind.
        foreach ($c in (Get-Descendants $Entry.pid)) { $targets.Add($c) }
        $targets.Reverse()
        $targets.Add([int]$Entry.pid)
    }
    # Children recorded at startup, in case the root already exited (orphans).
    foreach ($child in @($Entry.children)) {
        if ($null -ne $child -and (Test-OwnProcess $child) -and -not $targets.Contains([int]$child.pid)) { $targets.Add([int]$child.pid) }
    }
    foreach ($procId in $targets) {
        # A parent can exit on its own once its children are gone; skip it then.
        if (-not (Get-Process -Id $procId -ErrorAction SilentlyContinue)) { continue }
        try { Stop-Process -Id $procId -Force -ErrorAction Stop; $stopped++ } catch { }
    }
    return $stopped
}

if (-not (Test-Path $StateFile)) {
    Write-Info 'AI SMART BUS: khong co tien trinh nao do start.ps1 ghi nhan (logs\.devstack.json khong ton tai).'
    foreach ($port in 8000, 3000) {
        $listener = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($listener) {
            $owner = Get-Process -Id $listener.OwningProcess -ErrorAction SilentlyContinue
            Write-Info ("  Cong {0} dang duoc dung boi PID {1} ({2}); khong do start.ps1 tao nen KHONG dung." -f $port, $listener.OwningProcess, $owner.ProcessName)
        }
    }
    exit 0
}

$state = Get-Content $StateFile -Raw | ConvertFrom-Json
# Move the state file aside before stopping anything: a foreground start.ps1
# sees it disappear and treats the stop as requested, not as a crash.
$StoppingFile = Join-Path $Root 'logs\.devstack.stopping.json'
Move-Item $StateFile $StoppingFile -Force
foreach ($svc in @($state.services)) {
    $count = Stop-Tree $svc
    if ($count -gt 0) { Write-Info ("  {0}: da dung {1} tien trinh (PID goc {2})." -f $svc.name, $count, $svc.pid) }
    else { Write-Info ("  {0}: da dung tu truoc." -f $svc.name) }
}

# Wait until the ports are released, so a restart right after works.
$deadline = (Get-Date).AddSeconds(10)
foreach ($svc in @($state.services)) {
    while ((Get-NetTCPConnection -LocalPort $svc.port -State Listen -ErrorAction SilentlyContinue) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 200 }
    $still = Get-NetTCPConnection -LocalPort $svc.port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($still) { Write-Warning ("Cong {0} van dang mo boi PID {1} (khong thuoc start.ps1 hoac chua thoat)." -f $svc.port, $still.OwningProcess) }
}

Remove-Item $StoppingFile -Force -ErrorAction SilentlyContinue
Write-Info 'AI SMART BUS: da dung frontend va backend.'
