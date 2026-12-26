<#
.SYNOPSIS
    Configure a completely silent (zero console window popup) Windows Scheduled Task
    that syncs local OKX finance signals every N minutes using pythonw.exe.

.DESCRIPTION
    Directly invokes GUI-subsystem pythonw.exe (NO cmd.exe, NO .bat, NO powershell wrapper),
    guaranteeing zero console window flashes on every cycle. Logs are written to
    data/finance/local_okx_sync.log (auto-rotated at 1 MiB).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\scripts\setup_finance_sync_task.ps1 -IntervalMinutes 2
    powershell -ExecutionPolicy Bypass -File .\scripts\setup_finance_sync_task.ps1 -Status
    powershell -ExecutionPolicy Bypass -File .\scripts\setup_finance_sync_task.ps1 -RunNow
    powershell -ExecutionPolicy Bypass -File .\scripts\setup_finance_sync_task.ps1 -Uninstall
#>

param(
    [int]$IntervalMinutes = 2,
    [double]$MaxCloudAgeHours = 2.5,
    [switch]$Uninstall,
    [switch]$RunNow,
    [switch]$Status
)

$ErrorActionPreference = "Stop"
$TaskName = "AINewsRadar_FinanceLocalSync"
$WorkspaceDir = (Get-Item $PSScriptRoot).Parent.FullName
$ScriptPath = Join-Path $WorkspaceDir "scripts\finance_local_feed.py"
$LogPath = Join-Path $WorkspaceDir "data\finance\local_okx_sync.log"

if ($IntervalMinutes -lt 1) {
    $IntervalMinutes = 1
}

if ($Status) {
    $t = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if (-not $t) {
        Write-Host "Task '$TaskName' is not installed." -ForegroundColor Yellow
        exit 1
    }
    $info = Get-ScheduledTaskInfo -TaskName $TaskName
    [PSCustomObject]@{
        TaskName   = $t.TaskName
        State      = $t.State
        Execute    = $t.Actions[0].Execute
        Arguments  = $t.Actions[0].Arguments
        Interval   = ($t.Triggers | ForEach-Object { $_.Repetition.Interval }) -join ","
        Hidden     = $t.Settings.Hidden
        LastRun    = $info.LastRunTime
        NextRun    = $info.NextRunTime
        LastResult = $info.LastTaskResult
    } | Format-List
    if (Test-Path $LogPath) {
        Write-Host "--- Recent log tail ($LogPath) ---" -ForegroundColor Cyan
        Get-Content -Path $LogPath -Tail 5 -Encoding UTF8
    }
    exit 0
}

if ($Uninstall) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed scheduled task: $TaskName" -ForegroundColor Green
    exit 0
}

if ($RunNow) {
    Start-ScheduledTask -TaskName $TaskName
    Start-Sleep -Seconds 3
    $info = Get-ScheduledTaskInfo -TaskName $TaskName
    Write-Host "Triggered $TaskName (LastRun=$($info.LastRunTime), LastResult=$($info.LastTaskResult))" -ForegroundColor Green
    exit 0
}

# Resolve GUI-subsystem pythonw.exe (zero console popup guaranteed)
$PythonwPath = (Get-Command pythonw.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source)
if (-not $PythonwPath) {
    $PythonPath = (Get-Command python.exe -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source)
    if ($PythonPath) {
        $Candidate = Join-Path (Split-Path $PythonPath -Parent) "pythonw.exe"
        if (Test-Path $Candidate) {
            $PythonwPath = $Candidate
        }
    }
}
if (-not $PythonwPath -or -not (Test-Path $PythonwPath)) {
    throw "pythonw.exe not found in PATH."
}

$Arguments = "`"$ScriptPath`" --sync --max-cloud-age-hours $MaxCloudAgeHours --log-file `"$LogPath`""
$Action = New-ScheduledTaskAction -Execute $PythonwPath -Argument $Arguments -WorkingDirectory $WorkspaceDir
$Trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes)
$Settings = New-ScheduledTaskSettingsSet `
    -Hidden `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 10) `
    -MultipleInstances IgnoreNew
$Principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Principal $Principal `
    -Description "Silent background ETag sync for AI News Radar / OKX local finance signals via pythonw.exe (no console window)." `
    -Force | Out-Null

Start-ScheduledTask -TaskName $TaskName
Write-Host "Registered and started '$TaskName' (every ${IntervalMinutes}m via pythonw.exe, Hidden=True, zero console window)." -ForegroundColor Green
Write-Host "  Execute  : $PythonwPath"
Write-Host "  Arguments: $Arguments"
Write-Host "  LogFile  : $LogPath"
