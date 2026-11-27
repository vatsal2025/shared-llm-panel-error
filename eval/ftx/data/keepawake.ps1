$sig = '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
$k = Add-Type -MemberDefinition $sig -Name KA -Namespace W -PassThru
while ($true) {
  $k::SetThreadExecutionState([uint32]"0x80000001") | Out-Null
  $alive = Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like '*collect.py*' }
  if (-not $alive) { break }
  Start-Sleep -Seconds 60
}
$k::SetThreadExecutionState([uint32]"0x80000000") | Out-Null
