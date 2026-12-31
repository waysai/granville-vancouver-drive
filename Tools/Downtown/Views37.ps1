param([string]$Name='Drive37',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 4 1440p Round 2 Corridor Kit Variety showcase views:
# 1: Alberni Street Luxury Row (Champagne Brass Portals, Dark Granite, Vertical Fins & Luxury Vitrines)
# 2: Burrard & Georgia Art Deco Financial Canyon (Monumental Sandstone/Bronze Lobbies, Stepped Crowns & Sconces)
# 3: Beach Ave & English Bay Coastal Promenade (West Coast Cedar Fins, Bistro Tables, Patio Umbrellas & String Lights)
# 4: Crosstown Indie Lofts on Homer St (4K Heritage Brick, Stepped Victorian Arch Hoods, Bistro Tables & Warm Lofts)
$views=@(
    @{ Id=1; Tag='Alberni_LuxuryRow';      Extra=@('-ExecCmds="BugItGo -19285 -127426 2527 0 -135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='Burrard_ArtDecoCanyon';  Extra=@('-ExecCmds="BugItGo 1415 -103637 2352 0 135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='BeachAve_CoastalCedar';  Extra=@('-ExecCmds="BugItGo -147166 -136790 80 0 -83 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=4; Tag='Crosstown_HomerLofts';   Extra=@('-ExecCmds="BugItGo 35191 -51619 1482 0 135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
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
