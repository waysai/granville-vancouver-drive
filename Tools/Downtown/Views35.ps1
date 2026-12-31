param([string]$Name='Drive35',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 3 1440p Phase 2 Hero Corridor showcase views:
# 1: Robson Street Flagship Retail (3D Limestone/Glass Podiums, Cantilevered Canopies & Illuminated Fascias)
# 2: Davie Village & Bute St Rainbow Crosswalks (West End Brick Bistros, String Lights & Pride Crosswalks)
# 3: Chinatown E Pender St (Ornate Crimson/Emerald Balconies, Hanging Red Lanterns & Heritage Signage)
$views=@(
    @{ Id=1; Tag='Robson_Flagship';     Extra=@('-ExecCmds="BugItGo -17264 -109884 2661 0 -135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='Davie_Rainbow';       Extra=@('-ExecCmds="BugItGo -79396 -78534 3530 -6 -135 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='Chinatown_Pender';    Extra=@('-ExecCmds="BugItGo 140130 -65704 -180 0 1 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=4; Tag='GranvilleIsl_Hub';    Extra=@('-ExecCmds="BugItGo -94160 30600 -160 -2 -90 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
)

foreach($v in $views){
    if($OnlyView -gt 0 -and $v.Id -ne $OnlyView){continue}
    $id=$v.Id
    $tag=$v.Tag
    $log="$root/Saved/$Name-View$id-$tag.log"
    $start=Get-Date
    $argsUE=@(
        '-unattended','-NoSplash','-NoSound','-RenderOffscreen','-windowed',
        "-ResX=$ResX","-ResY=$ResY",'-benchmark','-fps=30','-benchmarkseconds=2.0','-dumpmovie',
        "-abslog=`"$log`""
    ) + $v.Extra
    $p=Start-Process "$game/Binaries/Win64/Granville.exe" -ArgumentList $argsUE -WindowStyle Hidden -Wait -PassThru
    if($p.ExitCode -ne 0){throw "Failed view $id ($tag): exit $($p.ExitCode), see $log"}
    if(!(Select-String -Path $log -SimpleMatch -Pattern $v.Verify -Quiet)){throw "View $id ($tag) missing expected log marker '$($v.Verify)', see $log"}
    $pic=Get-ChildItem "$game/Saved/Screenshots/Windows/*.png" | Where-Object LastWriteTime -ge $start | Sort-Object Name | Select-Object -Last 1
    if(!$pic){throw "No screenshot captured for view $id ($tag)"}
    $dst="$prev/$Name-View$id-$tag.png"
    Copy-Item $pic.FullName $dst -Force
    Write-Output "View $id ($tag) -> $dst"
}
