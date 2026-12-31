param([string]$Name='Drive10')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Mainland/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null
foreach($view in 1..3){
    $log="$root/Saved/$Name-View$view.log"
    $start=Get-Date
    $argsUE=@('-unattended','-NoSplash','-NoSound','-RenderOffscreen','-windowed','-ResX=1440','-ResY=810','-benchmark','-fps=30','-benchmarkseconds=1.8','-dumpmovie',"-MainlandView=$view","-abslog=`"$log`"")
    $p=Start-Process "$game/Binaries/Win64/Granville.exe" -ArgumentList $argsUE -WindowStyle Hidden -Wait -PassThru
    if($p.ExitCode -or !(Select-String "Mainland inspection view $view" $log -Quiet)){throw "Failed inspection $log"}
    $pic=Get-ChildItem "$game/Saved/Screenshots/Windows/*.png" |Where-Object LastWriteTime -ge $start |Sort-Object Name|Select-Object -Last 1
    Copy-Item $pic.FullName "$prev/$Name-View$view.png"
    Write-Output "$view $($pic.Name)"
}
