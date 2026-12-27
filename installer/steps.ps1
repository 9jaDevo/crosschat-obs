# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
# What CrossChat's setup program does besides copying files. Setup runs it hidden (no console window) through NSIS's
# nsExec, with Windows PowerShell 5.1:
#   -Step stop-hub     stop CrossChat (and the demo), note an OBS-started hub to restart, and move the version that is there
#                      to "old version", so that setup copies the new one to an empty place. Exit code 3 when another program
#                      holds a file (printed: which): the version is still there. Any other but 0 (printed: what went
#                      wrong) needs put-back
#   -Step put-back     the version that was there again, after it could not be moved or the new one not be written
#   -Step obs-status   print on | running | off: OBS's WebSocket server is on; or it's off and OBS is open; or both off
#   -Step finish       a first config.json, OBS's WebSocket server (with -EnableWebSocket), the hub again for an open
#                      OBS, and the OBS script's path on the clipboard
#   -Step uninstall    stop CrossChat; with -Backup, copy your settings and themes to Documents\CrossChat backup, and with
#                      -BackupLogs your chat history
param(
    [Parameter(Mandatory = $true)][ValidateSet('stop-hub', 'put-back', 'obs-status', 'finish', 'uninstall')][string]$Step,
    [string]$App = (Join-Path $env:LOCALAPPDATA 'CrossChat'),
    [switch]$EnableWebSocket,
    [switch]$Backup,
    [switch]$BackupLogs,
    [string]$KeepIn = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'CrossChat backup')
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2
$App = $App.TrimEnd('\')
$OldVersion = Join-Path $App 'old version'
$Whole = Join-Path $OldVersion 'whole'                   # there from when the copy is complete until the new version is
$Folders = 'hub', 'extension', 'obs', 'python', 'docs', 'installer', 'scripts'
$Files = 'config.example.json', 'README.md', 'CHANGELOG.md', 'LICENSE', 'THIRD_PARTY_NOTICES.md', 'SECURITY.md', 'PRIVACY.md',
         'Install.cmd', 'Uninstall.cmd', 'uninstall.exe'
$RestartNote = Join-Path $env:TEMP 'CrossChat-restart.txt'
$WebSocket = Join-Path $env:APPDATA 'obs-studio\plugin_config\obs-websocket\config.json'

# CrossChat's hubs: python(w).exe running hub.py from this folder (OBS starts it as ...\obs\..\hub\hub.py).
function Hubs {
    @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object {
        $_.CommandLine -and $_.CommandLine.IndexOf($App + '\', [StringComparison]::OrdinalIgnoreCase) -ge 0 -and $_.CommandLine -like '*hub.py*'
    })
}

function Stop-Hubs {
    # (stopped twice: OBS's script restarts a hub that stops with an error within seconds, unless hub.py is gone)
    for ($round = 0; $round -lt 2; $round++) {
        foreach ($p in Hubs) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
        if ($round -eq 0) {                                                              # replaced or removed in a moment
            Move-Item (Join-Path $App 'hub\hub.py') (Join-Path $App 'hub\hub.py.old') -Force -ErrorAction SilentlyContinue
        }
        for ($i = 0; $i -lt 40 -and @(Hubs).Count; $i++) { Start-Sleep -Milliseconds 250 }
    }
}

# The first of CrossChat's program files another program holds open, or nothing. (An antivirus lets go within seconds.)
function Held {
    $files = @(foreach ($name in $Folders) { Get-ChildItem (Join-Path $App $name) -Recurse -File -Force -ErrorAction SilentlyContinue }) +
             @(foreach ($name in $Files) { Get-Item (Join-Path $App $name) -Force -ErrorAction SilentlyContinue })
    for ($i = 0; $i -lt 10; $i++) {
        $held = $null
        foreach ($file in $files) {
            try { [IO.File]::Open($file.FullName, 'Open', 'ReadWrite', 'None').Close() }
            catch [IO.FileNotFoundException], [IO.DirectoryNotFoundException] { }
            catch [IO.IOException] { $held = $file.FullName; break }
            catch [UnauthorizedAccessException] { }                                      # marked read-only: can be replaced
        }
        if (-not $held) { return }
        Start-Sleep -Milliseconds 500
    }
    return $held
}

# CrossChat's program files, and nothing else, from one folder to another, which then has just these.
function Copy-Program($from, $to) {
    foreach ($name in $Folders + $Files) { if (-not (Test-Path (Join-Path $from $name))) { Remove-Program $to $name } }
    foreach ($name in $Folders) {
        if (Test-Path (Join-Path $from $name)) {
            & robocopy (Join-Path $from $name) (Join-Path $to $name) /MIR /R:10 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
            if ($LASTEXITCODE -ge 8) { throw "$name could not be copied (robocopy $LASTEXITCODE)" }
        }
    }
    & robocopy $from $to $Files /R:10 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "the documents could not be copied (robocopy $LASTEXITCODE)" }
}

# One of CrossChat's folders or files away. (An empty folder may stay: a window open in it holds it, and it harms nothing.)
function Remove-Program($from, $name) {
    $path = Join-Path $from $name
    for ($i = 0; Test-Path $path; $i++) {
        Remove-Item $path -Recurse -Force -ErrorAction SilentlyContinue
        $left = @(Get-ChildItem $path -Recurse -File -Force -ErrorAction SilentlyContinue)
        if (-not $left.Count) { return }
        if ($i -ge 20) { throw "$($left[0].FullName) could not be removed" }
        Start-Sleep -Milliseconds 250
    }
}

# hub.py, which Stop-Hubs put aside, in its place again.
function Restore-Hub($folder) {
    $aside = Join-Path $folder 'hub\hub.py.old'; $hub = Join-Path $folder 'hub\hub.py'
    for ($i = 0; Test-Path $aside; $i++) {
        try { Move-Item $aside $hub -Force; return }
        catch { if ($i -ge 20) { Copy-Item $aside $hub -Force; return }; Start-Sleep -Milliseconds 250 }
    }
}

function Restore-OldVersion {
    if (Test-Path $Whole) { Copy-Program $OldVersion $App }
    if (Test-Path $OldVersion) { Remove-Item $OldVersion -Recurse -Force }
}

# The hub an open OBS had started, once more.
function Start-HubAgain {
    if (-not (Test-Path $RestartNote)) { return }
    $line = Get-Content $RestartNote -Raw
    Remove-Item $RestartNote -Force
    if ($line -match '--obs-pid (\d+)' -and (Get-Process -Id $Matches[1] -ErrorAction SilentlyContinue)) {
        $obsPid = $Matches[1]
        $obsConfig = if ($line -match '--obs-config "([^"]+)"') { $Matches[1] } else { Join-Path $env:APPDATA 'obs-studio' }
        Start-Process (Join-Path $App 'python\pythonw.exe') -WorkingDirectory (Join-Path $App 'hub') `
            -ArgumentList "`"$(Join-Path $App 'hub\hub.py')`" --obs-pid $obsPid --obs-config `"$obsConfig`""
    }
}

switch ($Step) {
    'stop-hub' {
        $restart = ''
        foreach ($p in Hubs) {
            if ($p.CommandLine -match '--obs-pid (\d+)' -and $p.CommandLine -notmatch '--demo') { $restart = $p.CommandLine }
        }
        Stop-Hubs
        if ($restart) { Set-Content -Path $RestartNote -Value $restart -Encoding UTF8 }
        elseif (Test-Path $RestartNote) { Remove-Item $RestartNote -Force }
        $code = 0
        try {
            if (Test-Path $OldVersion) { Restore-OldVersion; Stop-Hubs }             # the setup before this one was cut off
            $held = Held
            if ($held) { $code = 3; $why = $held.Substring($App.Length + 1) -replace 'hub\.py\.old$', 'hub.py' }
            else {
                New-Item -ItemType Directory -Force $OldVersion | Out-Null               # (a first setup keeps an empty one)
                Copy-Program $App $OldVersion
                Restore-Hub $OldVersion
                Set-Content $Whole ''
                foreach ($name in $Folders + $Files) { Remove-Program $App $name }
            }
        }
        catch { $code = 4; $why = $_.Exception.Message }
        if ($code -eq 3) {
            Restore-Hub $App
            Start-HubAgain
        }
        if ($code) {
            [Console]::Out.Write($why)
            exit $code
        }
    }
    'put-back' {
        Restore-OldVersion
        Restore-Hub $App
        Start-HubAgain
    }
    'obs-status' {
        $on = $false
        if (Test-Path $WebSocket) { try { $on = [bool]((Get-Content $WebSocket -Raw | ConvertFrom-Json).server_enabled) } catch { } }
        $state = if ($on) { 'on' } elseif (Get-Process obs64 -ErrorAction SilentlyContinue) { 'running' } else { 'off' }
        [Console]::Out.Write($state)
    }
    'finish' {
        $python = Join-Path $App 'python\python.exe'
        $setup = Join-Path $App 'hub\setup_config.py'
        & $python $setup ensure (Join-Path $App 'config.example.json') (Join-Path $App 'config.json')
        if ($LASTEXITCODE -ne 0) { throw 'could not write config.json' }
        if ($EnableWebSocket) {
            & $python $setup websocket $WebSocket
            if ($LASTEXITCODE -ne 0) { throw "could not turn on OBS's WebSocket server" }
        }
        Start-HubAgain
        try { Set-Clipboard -Value (Join-Path $App 'obs\crosschat.lua') } catch { }
    }
    'uninstall' {
        Stop-Hubs
        $wanted = @()
        if ($Backup) { $wanted += 'config.json', 'themes', 'quick.json', 'filters.json', 'tts.json' }
        if ($BackupLogs) { $wanted += 'logs' }
        $mine = @($wanted | ForEach-Object { Join-Path $App $_ } | Where-Object { Test-Path $_ })
        if ($mine) {
            New-Item -ItemType Directory -Force $KeepIn | Out-Null
            foreach ($item in $mine) { Copy-Item $item $KeepIn -Recurse -Force }
        }
    }
}
