# Runs the Shabbat-times PDF script for the Windows scheduled task.
# Never runs on Shabbat: skips from Friday 15:00 through the end of Saturday
# (matters when a missed 08:00 run is started late). Yom Tov is not checked.
$now = Get-Date
$dir = Join-Path $env:USERPROFILE "Documents\ShabbatTimes"
$log = Join-Path $dir "last-run.log"
New-Item -ItemType Directory -Force $dir | Out-Null

if (($now.DayOfWeek -eq 'Friday' -and $now.Hour -ge 15) -or $now.DayOfWeek -eq 'Saturday') {
    "skipped $($now.ToString('yyyy-MM-dd HH:mm')): Shabbat window" | Out-File $log -Encoding utf8
    exit 0
}

$py = Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\python.exe"
$script = Join-Path $PSScriptRoot "make_shabbat_pdf.py"
# cmd redirection keeps Python's UTF-8 output intact in the log
cmd /c "`"`"$py`" -I `"$script`" > `"$log`" 2>&1`""
exit $LASTEXITCODE
