# sonde_poste.ps1: read-only health probe for the expedition bench laptop (2026-10-07).
# Run it on the bench when the station is slow, and once right after a restart as the baseline.
# Paste the whole file into a PowerShell window (or: powershell -ExecutionPolicy Bypass -File sonde_poste.ps1).

# CBDOO bench probe. READ-ONLY: it changes nothing on the station (no kill, no restart, no setting).
# The only file it writes is a CSV in %TEMP%. Paste it into a PowerShell window on the bench laptop
# when it is slow (and once right after a restart, as the baseline). Ctrl+C stops it.
$Every = 60; $Count = 30                      # one sample a minute for 30 minutes
$base  = 'http://127.0.0.1:8000'
$dir   = Join-Path $env:LOCALAPPDATA 'CBDOO Station'
# the day's log since 2026-10-12 (logs\station-YYYY-MM-DD.log); station.log on an older build
$logf  = (Get-ChildItem (Join-Path $dir 'logs') -Filter 'station-*.log' -ErrorAction SilentlyContinue |
          Sort-Object Name | Select-Object -Last 1).FullName
if (-not $logf) { $logf = Join-Path $dir 'station.log' }
$phot  = Join-Path $dir 'photos'
$csv   = Join-Path $env:TEMP ('cbdoo-sonde-' + (Get-Date -Format 'yyyyMMdd-HHmm') + '.csv')
$inv   = [Globalization.CultureInfo]::InvariantCulture
$lan   = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
          Where-Object { $_.IPAddress -like '192.168.*' } | Select-Object -First 1).IPAddress
function Ms([string]$url) {   # "code:ms", via curl.exe (Invoke-WebRequest adds ~2 s on its first call)
  $o = (& curl.exe -s -o NUL -m 30 -w '%{http_code} %{time_total}' $url 2>$null) -join ''
  if (-not $o) { return 'fail' }
  $p = $o -split ' '
  return ('{0}:{1}' -f $p[0], [int]([double]::Parse($p[1], $inv) * 1000))
}
Write-Host '===== BUILD, BOOT, PROCESS TREE (once) =====' -ForegroundColor Cyan
(& curl.exe -s -m 10 "$base/version") -join ''
foreach ($k in 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{8F3C2A51-6D1E-4B7A-9C2F-CBD000057A71}_is1',
               'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\{8F3C2A51-6D1E-4B7A-9C2F-CBD000057A71}_is1') {
  Get-ItemProperty $k -ErrorAction SilentlyContinue | Select-Object DisplayVersion, InstallDate | Format-List
}
'PC boot : ' + (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
Get-CimInstance Win32_Process -Filter "Name='cbdoo-station.exe'" |
  Select-Object ProcessId, ParentProcessId, CreationDate, CommandLine | Format-List
Get-NetTCPConnection -LocalPort 8000,8001 -State Listen -ErrorAction SilentlyContinue |
  Select-Object LocalAddress, LocalPort, OwningProcess | Format-Table -AutoSize
Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object Status -eq 'Up' |
  Select-Object Name, InterfaceDescription, LinkSpeed | Format-Table -AutoSize
netsh wlan show interfaces
Write-Host "--- $logf : watchdog lines, bind errors, tracebacks (last 4000 lines) ---" -ForegroundColor Cyan
Get-Content $logf -Tail 4000 -Encoding UTF8 -ErrorAction SilentlyContinue |
  Select-String 'veille :|porte distante :|redémarrage :|10048|Traceback|Exception in|database is locked|MemoryError|keepalive ping|_loop_writing' |
  Select-Object -Last 30 | ForEach-Object { $_.Line }
Write-Host '--- Windows events, last 8 h (low memory, crashes, hangs, Wi-Fi, USB, display) ---' -ForegroundColor Cyan
Get-WinEvent -FilterHashtable @{LogName='System','Application'; Level=1,2,3; StartTime=(Get-Date).AddHours(-8)} -ErrorAction SilentlyContinue |
  Where-Object { $_.ProviderName -match 'Resource-Exhaustion|Application Error|Application Hang|Kernel-Power|WLAN|Netwtw|Tcpip|Display|USBXHCI|usbhub|Kernel-PnP' } |
  Select-Object -First 30 TimeCreated, ProviderName, Id, @{n='Msg';e={($_.Message -split "`n")[0]}} | Format-Table -AutoSize -Wrap

Write-Host "===== SAMPLES every $Every s -> $csv =====" -ForegroundColor Cyan
for ($i = 0; $i -lt $Count; $i++) {
  $os  = Get-CimInstance Win32_OperatingSystem
  $st  = @(Get-CimInstance Win32_Process -Filter "Name='cbdoo-station.exe'")
  $srv = @($st | Where-Object { $_.CommandLine -notlike '*--service*' })
  $ch  = @(Get-CimInstance Win32_Process -Filter "Name='chrome.exe'" | Where-Object { $_.CommandLine -like '*cbdoo-station*' })
  $gpu = @($ch | Where-Object { $_.CommandLine -like '*--type=gpu-process*' })
  $cap = @($ch | Where-Object { $_.CommandLine -like '*video_capture*' })
  $tcp = @(Get-NetTCPConnection -LocalPort 8000,8001 -ErrorAction SilentlyContinue | Where-Object { $_.State -ne 'Listen' })
  $tab = @($tcp | Where-Object { $_.LocalPort -eq 8000 -and $_.RemoteAddress -like '192.168.*' })
  $etat = $null
  try { $etat = ((& curl.exe -s -m 30 "$base/poste/etat") -join '') | ConvertFrom-Json } catch { }
  $wl  = @(netsh wlan show interfaces)
  $sig = ($wl | Where-Object { $_ -match '^\s*Signal\s*:' } | ForEach-Object { ($_ -split ':')[-1].Trim() }) -join ''
  $rate = ($wl | Where-Object { $_ -match 'Mbps|Mbit' } | ForEach-Object { ($_ -split ':')[-1].Trim() }) -join '/'
  $ph  = Get-ChildItem $phot -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum
  $lg  = Get-Item $logf -ErrorAction SilentlyContinue
  $row = [pscustomobject][ordered]@{
    heure        = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    srv_pids     = ($srv | ForEach-Object { $_.ProcessId }) -join '+'
    srv_wsMB     = [int](($srv | Measure-Object WorkingSetSize -Sum).Sum / 1MB)
    srv_privMB   = [int](($srv | Measure-Object PrivatePageCount -Sum).Sum / 1MB)
    srv_threads  = ($srv | Measure-Object ThreadCount -Sum).Sum
    srv_handles  = ($srv | Measure-Object HandleCount -Sum).Sum
    chrome_n     = $ch.Count
    chrome_privMB= [int](($ch | Measure-Object PrivatePageCount -Sum).Sum / 1MB)
    chrome_handles=($ch | Measure-Object HandleCount -Sum).Sum
    chrome_gpuMB = [int](($gpu | Measure-Object PrivatePageCount -Sum).Sum / 1MB)
    chrome_capMB = [int](($cap | Measure-Object PrivatePageCount -Sum).Sum / 1MB)
    cap_started  = ($cap | ForEach-Object { $_.CreationDate.ToString('HH:mm:ss') }) -join '+'
    ms_404_loop  = Ms "$base/zz-sonde"          # event loop only
    ms_version   = Ms "$base/version"           # + worker thread, no lock
    ms_carriers  = Ms "$base/carriers"          # what the watchdog probes (1 s limit)
    ms_etat      = Ms "$base/poste/etat"        # + Poste.lock + SQLite
    ms_etat_lan  = if ($lan) { Ms "http://${lan}:8000/poste/etat" } else { '' }
    journal_att  = if ($etat -and $etat.journal) { $etat.journal.attente } else { '' }
    journal_err  = if ($etat -and $etat.journal -and $etat.journal.erreur) { ([string]$etat.journal.erreur).Substring(0, [Math]::Min(60, ([string]$etat.journal.erreur).Length)) } else { '' }
    feuille_a    = if ($etat -and $etat.chargement) { [string]$etat.chargement.a } else { '' }
    tcp          = ($tcp | Group-Object LocalPort, State | ForEach-Object { '{0}={1}' -f ($_.Name -replace ', ', '/'), $_.Count }) -join ' '
    tablet_conns = ($tab | ForEach-Object { '{0}:{1}' -f $_.RemoteAddress, $_.State }) -join ' '
    wifi_signal  = $sig
    wifi_rates   = $rate
    freeMB       = [int]($os.FreePhysicalMemory / 1KB)
    freeVirtMB   = [int]($os.FreeVirtualMemory / 1KB)
    c_freeGB     = [math]::Round((Get-PSDrive C).Free / 1GB, 1)
    photos_n     = $ph.Count
    photos_GB    = [math]::Round(($ph.Sum / 1GB), 2)
    log_MB       = if ($lg) { [math]::Round($lg.Length / 1MB, 1) } else { '' }
  }
  $row | Export-Csv $csv -Append -NoTypeInformation -Encoding UTF8
  $row | Format-List | Out-String | Write-Host
  if ($i -lt $Count - 1) { Start-Sleep -Seconds $Every }
}
"CSV saved: $csv"
