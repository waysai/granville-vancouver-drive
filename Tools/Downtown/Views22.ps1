param([string]$Name='Drive22',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 3 1440p Phase 1 (Drive22) Stanley Park Drive verification views:
# 1: Brockton Point Lighthouse & Stanley Park Drive coastal curve
# 2: Prospect Point cliffside road & terrace overlooking Lions Gate Bridge necklace lights
# 3: Second Beach old-growth rainforest drive & English Bay freighters
$views=@(
    @{ Id=1; Tag='BrocktonPoint_Lighthouse'; Extra=@('-ExecCmds="BugItGo 26000 -282000 720 -5 -32 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='ProspectPoint_LionsGate';  Extra=@('-ExecCmds="BugItGo -152670 -419000 6350 -8 -55 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='SecondBeach_ForestDrive';  Extra=@('-ExecCmds="BugItGo -250590 -298270 1550 -5 110 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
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
