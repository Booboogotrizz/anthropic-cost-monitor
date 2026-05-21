# Installs a Windows scheduled task that runs api_balance_monitor.py every 6 hours.
# Run once as Administrator from the directory containing api_balance_monitor.py.

$taskName = "AnthropicCostMonitor"
$scriptPath = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) "api_balance_monitor.py"
$pythonExe = (Get-Command py.exe -ErrorAction SilentlyContinue).Source
if (-not $pythonExe) {
    $pythonExe = (Get-Command python.exe).Source
}

if (-not (Test-Path $scriptPath)) {
    Write-Error "Script not found at $scriptPath"
    exit 1
}

$action = New-ScheduledTaskAction -Execute $pythonExe -Argument "`"$scriptPath`""
$trigger = New-ScheduledTaskTrigger -Daily -At 6am
$trigger.Repetition = (New-ScheduledTaskTrigger -Once -At 6am -RepetitionInterval (New-TimeSpan -Hours 6) -RepetitionDuration (New-TimeSpan -Days 1)).Repetition
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RunOnlyIfNetworkAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Description "Polls Anthropic Cost API and sends Telegram alerts at spending thresholds" -Force

Write-Host "Installed scheduled task: $taskName"
Write-Host "Next run: $(((Get-ScheduledTask $taskName).Triggers[0].StartBoundary))"
Write-Host "Manual test: Start-ScheduledTask -TaskName $taskName"
