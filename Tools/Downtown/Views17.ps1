param([string]$Name='Drive17',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 3 1440p Phase 2 (Drive17) verification views:
# 1: Coal Harbour looking SE toward Canada Place 5 sails, illuminated Convention Centre glass podium & Coal Harbour marina yachts
# 2: Downtown skyline looking NW from Pacific Blvd / Nelson showing illuminated tower crowns, spires, red aviation beacons, Shangri-La & TD Tower
# 3: False Creek Marina looking E toward moored yachts, BC Place & Science World
$views=@(
    @{ Id=1; Tag='CoalHarbour_Marina'; Extra=@('-ExecCmds="BugItGo 26000 -184000 1600 4 28 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"');  Verify='BugItGo to:' }
    @{ Id=2; Tag='Skyline_Crowns';     Extra=@('-ExecCmds="BugItGo 45310 5736 1200 18 -125 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='FalseCreek_Marina';  Extra=@('-ExecCmds="BugItGo -12000 12000 950 2 10 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"');   Verify='BugItGo to:' }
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
