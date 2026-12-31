# Run from PowerShell with the editor closed. Optionally pass -EngineRoot D:\Epic\UE_5.x
param([string]$EngineRoot)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$project = Join-Path $root 'Granville.uproject'
$map = Join-Path $root 'Content\Maps\GranvilleBlockout.umap'
$config = Join-Path $root 'Config\DefaultEngine.ini'
if (Test-Path $map) { throw "Map exists. Move it in Unreal Editor before regenerating." }
if (!$EngineRoot) {
    $manifest = "$env:ProgramData\Epic\UnrealEngineLauncher\LauncherInstalled.dat"
    $engines = @()
    if (Test-Path $manifest) {
        $engines = @((Get-Content $manifest -Raw | ConvertFrom-Json).InstallationList |
            Where-Object AppName -Match '^UE_5\.\d+$' | Select-Object -ExpandProperty InstallLocation)
    }
    if (!$engines.Count) {
        $engines = @(Get-ChildItem "$env:ProgramFiles\Epic Games\UE_5.*" -Directory -ErrorAction SilentlyContinue |
            Select-Object -ExpandProperty FullName)
    }
    if ($engines.Count -ne 1) { throw 'Specify one installed UE5 folder with -EngineRoot.' }
    $EngineRoot = $engines[0]
}
$engine = Join-Path $EngineRoot Engine
$editor = Join-Path $engine 'Binaries\Win64\UnrealEditor-Cmd.exe'
if (!(Test-Path $editor)) { throw "Missing $editor" }
$v = Get-Content (Join-Path $engine 'Build\Build.version') -Raw | ConvertFrom-Json
if ($v.MajorVersion -ne 5) { throw 'Expected UE5.' }
$version = "5.$($v.MinorVersion)"
$source = Get-Content $project -Raw
$descriptor = $source | ConvertFrom-Json
if ($descriptor.EngineAssociation -and $descriptor.EngineAssociation -ne $version) { throw 'Project targets another engine version.' }
$plugins = Get-ChildItem (Join-Path $engine Plugins) -Filter '*.uplugin' -Recurse -File
foreach ($plugin in $descriptor.Plugins) {
    if ($plugin.Enabled -and $plugin.Name -notin $plugins.BaseName) { throw "Missing plugin $($plugin.Name)" }
}
$ini = Get-Content $config -Raw
if ($ini -match 'GameMapsSettings|EditorStartupMap|GameDefaultMap') { throw 'Review existing map settings before generating.' }
$log = Join-Path $root 'Saved\GranvilleSetup.log'
New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null
$scriptPath = Join-Path $PSScriptRoot 'roads.py'
$arguments = @("`"$project`"", "-ExecutePythonScript=`"$scriptPath`"", "-abslog=`"$log`"", '-unattended', '-nop4', '-nosplash', '-nosound')
$run = Start-Process -FilePath $editor -ArgumentList $arguments -WindowStyle Hidden -Wait -PassThru
if ($run.ExitCode -ne 0 -or !(Test-Path $map) -or !(Select-String -Path $log -Pattern 'LogPython: GRANVILLE_MAP_SAVED /Game/Maps/GranvilleBlockout' -Quiet)) {
    throw "Generation failed. Inspect $log and check for a partial map before retrying."
}
$utf8 = [Text.UTF8Encoding]::new($false)
[IO.File]::WriteAllText($project, ($source -replace '"EngineAssociation"\s*:\s*""', ('"EngineAssociation": "'+$version+'"')), $utf8)
$asset = '/Game/Maps/GranvilleBlockout.GranvilleBlockout'
[IO.File]::AppendAllText($config, "`r`n[/Script/EngineSettings.GameMapsSettings]`r`nEditorStartupMap=$asset`r`nGameDefaultMap=$asset`r`n", $utf8)
Write-Output "Saved GranvilleBlockout and set UE $version and default maps."
