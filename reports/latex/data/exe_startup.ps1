param($exe,$n)
$env:PATH="$env:SystemRoot\System32;$env:SystemRoot"
Remove-Item Env:PYTHONHOME,Env:PYTHONPATH,Env:VIRTUAL_ENV -ErrorAction SilentlyContinue
"python on PATH: $([bool](Get-Command python -ErrorAction SilentlyContinue))"
for($i=1;$i -le $n;$i++){
 $sw=[Diagnostics.Stopwatch]::StartNew()
 $p=Start-Process $exe -PassThru
 do{Start-Sleep -Milliseconds 20;$p.Refresh()}while(-not $p.HasExited -and $p.MainWindowHandle -eq 0 -and $sw.Elapsed.TotalSeconds -lt 90)
 $t=$sw.Elapsed.TotalSeconds
 if($p.HasExited){"run $i EXITED code $($p.ExitCode) at $t";continue}
 Start-Sleep 3;$p.Refresh()
 "run {0}: {1:N2} s; title '{2}'; responding {3}; RAM {4:N0} MiB" -f $i,$t,$p.MainWindowTitle,$p.Responding,($p.WorkingSet64/1MB)
 [void]$p.CloseMainWindow(); if(-not $p.WaitForExit(10000)){"  not closed, kill own pid";$p.Kill()}else{"  closed, exit $($p.ExitCode)"}
 Start-Sleep 2
}
