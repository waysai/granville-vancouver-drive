param([string]$Name='Drive43',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 6 matched 1440p Phase 3B/3C + 4 + 5A release verification views:
# 1: Mainland St Rainy Night (-Vehicle=0 HeroSedan — showroom CC-BY 4.0 sedan + custom alloys + preserved night reflections)
# 2: Burrard Bridge Morning (-Weather=4 -Vehicle=1 HeroCoupe — DRY matte road, smooth Coast Mountains, cobra lamps, sports coupe)
# 3: Gastown Steam Clock Morning (-Weather=4 -Vehicle=2 HeroSuv — Victorian Steam Clock w/ Roman-numeral dial, DRY brick, luxury SUV)
# 4: Stanley Park Prospect Point Morning (-Weather=4 — real ISM Douglas Fir/Red Cedar trees, darker mossy floor, zero sky wedge!)
# 5: BC Place & Pacific Blvd Morning (-Weather=4 — real ISM Maple/Oak trees, BC Place Gate A-H lower concourse portals!)
# 6: Robson St Morning (-Weather=4 — DRY matte asphalt, varied non-repeating storefront bays, zero white glare!)
$views=@(
    @{ Id=1; Tag='Mainland_HeroSedan';     Extra=@('-Weather=0','-Vehicle=0','-ExecCmds="Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='YaletownVehicleRigComponent:' }
    @{ Id=2; Tag='Burrard_HeroCoupe_Dry';  Extra=@('-Weather=4','-Vehicle=1','-ExecCmds="BugItGo -122040 -3170 2640 0 -115 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='SteamClock_HeroSuv';     Extra=@('-Weather=4','-Vehicle=2','-ExecCmds="BugItGo 95500 -109900 710 0 42 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=4; Tag='StanleyPark_Conifers';   Extra=@('-Weather=4','-Vehicle=0','-ExecCmds="BugItGo -152670 -421090 5900 0 28 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=5; Tag='BCPlace_PacificTrees';   Extra=@('-Weather=4','-Vehicle=0','-ExecCmds="BugItGo 70500 -10800 320 0 -108 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=6; Tag='Robson_Morning_Dry';     Extra=@('-Weather=4','-Vehicle=0','-ExecCmds="BugItGo -12078 -104735 2510 0 -135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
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
