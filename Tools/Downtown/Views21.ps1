param([string]$Name='Drive21',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 2 1440p Phase 6 (Drive21) live-traffic verification views (-TestTraffic enables streamed traffic + trolleybuses + yellow cabs + rain peds for capture!):
# 1: Granville Entertainment District with live TransLink trolleybus under overhead catenary wires, yellow cab, streamed sedans & neon!
# 2: Mainland Yaletown with live streamed traffic, multi-color parked fleet & umbrella pedestrians!
$views=@(
    @{ Id=1; Tag='Granville_LiveTraffic'; Extra=@('-TestTraffic', '-ExecCmds="BugItGo 7500 -66400 2050 8 -45.3 0, Input.+key Space, FOV 88, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='Mainland_LiveStreets';  Extra=@('-TestTraffic', '-ExecCmds="BugItGo 6395 -5980 200 6 135 0, Input.+key Space, FOV 88, ShowHUD 0, DisableAllScreenMessages"');     Verify='BugItGo to:' }
)

foreach($v in $views){
    if($OnlyView -gt 0 -and $v.Id -ne $OnlyView){continue}
    $id=$v.Id
    $tag=$v.Tag
    $log="$root/Saved/$Name-View$id-$tag.log"
    $start=Get-Date
    $argsUE=@(
        '-unattended','-NoSplash','-NoSound','-RenderOffscreen','-windowed',
        "-ResX=$ResX","-ResY=$ResY",'-benchmark','-fps=30','-benchmarkseconds=3.5','-dumpmovie',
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
