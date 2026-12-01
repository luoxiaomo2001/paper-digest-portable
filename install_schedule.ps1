# 注册 Windows 计划任务：默认每周一 09:00。
# edit.py 会用 -Time / -Days 参数调用它来修改时间。
# 不需要管理员权限，任务只对当前用户生效。
param(
    [string]$Time = "09:00",
    [string]$Days = "Monday"
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$bat = Join-Path $scriptDir "run_silent.bat"

if (-not (Test-Path $bat)) {
    Write-Host "找不到 run_silent.bat，请确认整个文件夹完整。"
    exit 1
}

try {
    $span = [TimeSpan]::ParseExact($Time, "hh\:mm", $null)
} catch {
    Write-Host "时间格式不对，请用 HH:mm，例如 09:00"
    exit 1
}
$at = [DateTime]::Today.Add($span)

$validDays = @(
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday"
)
$dayList = @($Days.Split(",") | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if ($dayList.Count -eq 0) {
    $dayList = @("Monday")
}
foreach ($day in $dayList) {
    if ($validDays -notcontains $day) {
        Write-Host "星期参数无效：$day"
        exit 1
    }
}

$action = New-ScheduledTaskAction -Execute $bat -WorkingDirectory $scriptDir
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $dayList -At $at
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries

Register-ScheduledTask `
    -TaskName "PaperDigestWeekly" `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Description "每周自动检索文献并发送邮件" `
    -Force | Out-Null

Write-Host ""
Write-Host "已设置：每 $($dayList -join '、') $Time 自动运行（任务名：PaperDigestWeekly）"
Write-Host "电脑当时没开机也没关系，开机后会补跑一次。"
Write-Host "想改时间或删除：运行 edit.bat，或在「任务计划程序」里操作。"
Write-Host "运行日志在本文件夹的 digest.log。"
