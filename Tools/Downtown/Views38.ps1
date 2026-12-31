param([string]$Name='Drive38',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 4 1440p Round 3 Corridor Kit Variety showcase views:
# 1: Stadium District & Marinaside (Beatty St — Open-Slat Steel Pergolas, Stadium-Teal Cornice Bars & Brewpubs)
# 2: Midtown Tech & Theatre Row (Hornby St — Brushed Steel & Limestone Portals, Amber Cornice Bars & Pergolas)
# 3: Coal Harbour & W Pender Heritage (W Pender St — Beaux-Arts Sandstone Pediments, Copper Patina & Bronze)
# 4: West End Village Lanes (Barclay St — 4K Brick, Sage Awnings, Colorful Flower Stalls, Bistro Tables & String Lights)
$views=@(
    @{ Id=1; Tag='Stadium_BeattyLofts';    Extra=@('-ExecCmds="BugItGo 66188 -40619 935 0 135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='Midtown_HornbyRow';      Extra=@('-ExecCmds="BugItGo -15214 -71971 2393 0 135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='CoalHarbour_WPender';    Extra=@('-ExecCmds="BugItGo 32580 -133002 1294 0 -135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=4; Tag='WestEnd_BarclayVillage'; Extra=@('-ExecCmds="BugItGo -67512 -128697 2707 0 -135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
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
