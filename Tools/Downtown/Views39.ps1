param([string]$Name='Drive39',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 4 1440p Round 4 West End Residential & Peninsula Completion showcase views:
# 1: West End Edwardian Heritage (Burnaby St — 4K Brick, Terracotta Awnings, Porch Lantern Pillars & Garden Hedges)
# 2: Mid-Century Modern West End (Cardero St — Terrazzo Cream, Mid-Century Teal, Breeze Blocks & Palm Foyers)
# 3: Stanley Park Edge Leafy Lanes (Gilford St — Cedar Timber, Sage Awnings, Porch Lanterns & Flower Stalls)
# 4: Coal Harbour / Railtown / Bute Studios (Bute St — Copper Patina, Open-Slat Pergolas & Bistro Tables)
$views=@(
    @{ Id=1; Tag='WestEnd_Edwardian';     Extra=@('-ExecCmds="BugItGo -96144 -79676 3178 0 -135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='WestEnd_MidCentury';    Extra=@('-ExecCmds="BugItGo -101419 -137740 1260 0 135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='StanleyEdge_Gilford';   Extra=@('-ExecCmds="BugItGo -122211 -185387 1118 0 135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=4; Tag='CoalRailtown_Bute';     Extra=@('-ExecCmds="BugItGo -66342 -95935 3816 0 135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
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
