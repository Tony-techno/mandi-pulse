$ErrorActionPreference = 'Stop'
$action = New-ScheduledTaskAction -Execute 'wsl.exe' -Argument '-d Ubuntu-24.04 -- bash /home/sharmaanvesh/projects/mandi-pulse/scripts/run_daily.sh'
$daily = New-ScheduledTaskTrigger -Daily -At 9:00AM
$logon = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$logon.Delay = 'PT2M'
$cls = Get-CimClass -ClassName MSFT_TaskEventTrigger -Namespace Root/Microsoft/Windows/TaskScheduler
$wake = New-CimInstance -CimClass $cls -ClientOnly
$wake.Subscription = '<QueryList><Query Id="0" Path="System"><Select Path="System">*[System[Provider[@Name=''Microsoft-Windows-Power-Troubleshooter''] and EventID=1]]</Select></Query></QueryList>'
$wake.Delay = 'PT2M'
$wake.Enabled = $true
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName 'MandiPulseDaily' -Action $action -Trigger @($daily, $logon, $wake) -Settings $settings -Description 'Mandi Pulse daily pipeline' -Force | Out-Null
(Get-ScheduledTask -TaskName 'MandiPulseDaily').Triggers | Format-List CimClass, Enabled, Delay
