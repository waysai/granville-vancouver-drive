param([string]$Name='Drive18',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 3 1440p Phase 3 (Drive18) verification views:
# 1: Granville Entertainment District with double yellow centerlines + district neon-tinted dynamic lighting
# 2: W Georgia / Burrard arterial with double yellow centerlines, white lane dashes & outer crosswalks
# 3: Pacific Blvd waterfront with double yellow centerlines, coastal LED lighting & BC Place skyline
$views=@(
    @{ Id=1; Tag='Granville_DistrictLight'; Extra=@('-ExecCmds="BugItGo 7500 -66400 2050 8 -45.3 0, Input.+key Space, FOV 88, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='Georgia_RoadMarkings';    Extra=@('-ExecCmds="BugItGo -12000 -104700 2650 6 45 0, Input.+key Space, FOV 88, ShowHUD 0, DisableAllScreenMessages"');  Verify='BugItGo to:' }
    @{ Id=3; Tag='Pacific_YellowLines';     Extra=@('-ExecCmds="BugItGo 45310 5736 -330 6 -22 0, Input.+key Space, FOV 96, ShowHUD 0, DisableAllScreenMessages"');    Verify='BugItGo to:' }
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
