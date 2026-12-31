param([string]$Name='Drive16',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 3 1440p Phase 1 (Drive16) verification views:
# 1: English Bay Beach looking W toward Inukshuk, beach promenade lamps & anchored cargo freighters
# 2: Stanley Park Gateway / Coal Harbour west looking NNW over conifers toward Lions Gate Bridge necklace lights & North Shore mountains
# 3: Lost Lagoon / Chilco St looking NW across Lost Lagoon & old-growth Douglas fir silhouettes
$views=@(
    @{ Id=1; Tag='EnglishBay_Inukshuk'; Extra=@('-ExecCmds="BugItGo -145000 -138500 260 4 -175 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='StanleyPark_LionsGate'; Extra=@('-ExecCmds="BugItGo -104000 -216000 1800 4 -96 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='LostLagoon_Forest';   Extra=@('-ExecCmds="BugItGo -135000 -206000 900 4 -138 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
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
