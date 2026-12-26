<#
.SYNOPSIS
    Configure a completely silent (zero console window popup) Windows Scheduled Task
    that syncs the LMSYS Arena Best Overall leaderboard daily via pythonw.exe.

.DESCRIPTION
    Directly invokes GUI-subsystem pythonw.exe (NO cmd.exe, NO .bat, NO powershell wrapper),
    fixing the previous space-in-path 0x80070002 failure and eliminating console popups.
    Logs are written to data/arena_sync.log (auto-rotated at 1 MiB).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\scripts\setup_daily_arena_task.ps1
    powershell -ExecutionPolicy Bypass -File .\scripts\setup_daily_arena_task.ps1 -Time "09:00"
    powershell -ExecutionPolicy Bypass -File .\scripts\setup_daily_arena_task.ps1 -Status
    powershell -ExecutionPolicy Bypass -File .\scripts\setup_daily_arena_task.ps1 -RunNow
    powershell -ExecutionPolicy Bypass -File .\scripts\setup_daily_arena_task.ps1 -Uninstall
#>

param(
    [string]$Time = "08:00",
    [switch]$Uninstall,
    [switch]$RunNow,
    [switch]$Status
)

$ErrorActionPreference = "Stop"
$TaskName = "AINewsRadar_DailyArenaSync"
$WorkspaceDir = (Get-Item $PSScriptRoot).Parent.FullName
$ScriptPath = Join-Path $WorkspaceDir "scripts\update_arena_leaderboard.py"
$LogPath = Join-Path $WorkspaceDir "data\arena_sync.log"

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
        Hidden     = $t.Settings.Hidden
        LastRun    = $info.LastRunTime
        NextRun    = $info.NextRunTime
        LastResult = $info.LastTaskResult
    } | Format-List
    if (Test-Path $LogPath) {
        Write-Host "--- Recent log tail ($LogPath) ---" -ForegroundColor Cyan
        Get-Content -Path $LogPath -Tail 10 -Encoding UTF8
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

$Arguments = "`"$ScriptPath`" --log-file `"$LogPath`""
$Action = New-ScheduledTaskAction -Execute $PythonwPath -Argument $Arguments -WorkingDirectory $WorkspaceDir
$Trigger = New-ScheduledTaskTrigger -Daily -At $Time
$Settings = New-ScheduledTaskSettingsSet `
    -Hidden `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 20) `
    -MultipleInstances IgnoreNew
$Principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Principal $Principal `
    -Description "Silent daily background LMSYS Arena leaderboard sync via pythonw.exe (no console window)." `
    -Force | Out-Null

Write-Host "Registered '$TaskName' (daily at $Time via pythonw.exe, Hidden=True, zero console window)." -ForegroundColor Green
Write-Host "  Execute  : $PythonwPath"
Write-Host "  Arguments: $Arguments"
Write-Host "  LogFile  : $LogPath"
