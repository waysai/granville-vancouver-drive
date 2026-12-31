param([string]$Name='Drive36',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 4 1440p final Hero Corridors + Citywide PBR + Storefront Bounce Pool showcase views:
# 1: Gastown Water St with live Warm Amber Storefront Bounce Pool on 4K wet brick road
# 2: Granville Entertainment District with live Magenta/Cyan Storefront Bounce Pool & Neon Blades
# 3: Chinatown E Pender St (fixed Chinatown-only signs + live Lantern Red Bounce Pool)
# 4: Granville Island Public Market Arcade + Waterfront Patio Umbrellas (exact deck centerline!)
$views=@(
    @{ Id=1; Tag='Gastown_BounceLights';   Extra=@('-ExecCmds="BugItGo 105861 -106464 -226 0 -165 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='Granville_BounceLights'; Extra=@('-ExecCmds="BugItGo -6212 -52528 1904 0 135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='Chinatown_BounceLights'; Extra=@('-ExecCmds="BugItGo 140130 -65704 -180 0 1 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=4; Tag='GranvilleIsl_MarketHub'; Extra=@('-Vehicle=2', '-StartHour=19.2', '-ExecCmds="BugItGo -94160 31000 -180 0 -90 0, Input.+key Space, FOV 96, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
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
