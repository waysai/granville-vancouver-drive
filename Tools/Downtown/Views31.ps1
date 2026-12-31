param([string]$Name='Drive31',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 2 1440p Phase 4 (Drive31) Sculpted Garage & Clean Unobstructed Cambie Bridge views:
# 1: Sculpted JDM Twin-Turbo Coupe on unobstructed Cambie Bridge at Golden Hour looking straight toward BC Place & Downtown!
# 2: Sculpted PNW Electric Touring SUV at Granville Island Public Market promenade (-94160, 31000, -190)!
$views=@(
    @{ Id=1; Tag='SculptedCoupe_CambieClean'; Extra=@('-Vehicle=1', '-StartHour=19.2', '-ExecCmds="BugItGo 53670 20180 1780 -2 -95 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='SculptedSuv_GranvilleIsl';  Extra=@('-Vehicle=2', '-StartHour=19.0', '-ExecCmds="BugItGo -94160 31000 -180 0 -18 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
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
