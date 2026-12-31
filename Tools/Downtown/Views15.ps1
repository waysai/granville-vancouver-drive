param([string]$Name='Drive15',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 6 1440p Phase 4 final showcase views:
# 1: Granville Entertainment District (fixed left-to-right ORPHEUM / COMMODORE / GRANVILLE neon, widebody Clear Coat sedan, trolley wires)
# 2: Gastown Water Street (wet red-brick road, Steam Clock + animated steam plume, Harbour Centre UFO tower rising behind!)
# 3: Coal Harbour / Waterfront (Canada Place 5 illuminated sails, Coal Harbour reflective water, North Shore Mountain ridge!)
# 4: Robson Street (parked widebody sedans, luxury retail canopies, patio umbrellas, bike racks, parallax rooms)
# 5: Pacific Blvd / False Creek waterfront (emerald bike lane, seawall, Cambie Bridge piers, BC Place, Science World, widebody sedan)
# 6: Beach Crescent / Vancouver House (twisting Vancouver House, Granville Bridge, grounded streetlamps)
$views=@(
    @{ Id=1; Tag='Granville_Neon';     Extra=@('-ExecCmds="BugItGo 7500 -66400 2050 8 -45.3 0, Input.+key Space, FOV 88, ShowHUD 0, DisableAllScreenMessages"');      Verify='BugItGo to:' }
    @{ Id=2; Tag='Gastown_Harbour';    Extra=@('-ExecCmds="BugItGo 99500 -108200 -140 8 164 0, Input.+key Space, FOV 88, ShowHUD 0, DisableAllScreenMessages"');      Verify='BugItGo to:' }
    @{ Id=3; Tag='CoalHarbour_Sails';  Extra=@('-ExecCmds="BugItGo 22000 -148000 1800 5 -18 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"');      Verify='BugItGo to:' }
    @{ Id=4; Tag='Robson_Parked';      Extra=@('-ExecCmds="BugItGo -12000 -104700 2650 6 45 0, Input.+key Space, FOV 88, ShowHUD 0, DisableAllScreenMessages"');     Verify='BugItGo to:' }
    @{ Id=5; Tag='FalseCreek_BCPlace'; Extra=@('-ExecCmds="BugItGo 45310 5736 -330 6 -22 0, Input.+key Space, FOV 96, ShowHUD 0, DisableAllScreenMessages"');        Verify='BugItGo to:' }
    @{ Id=6; Tag='VancouverHouse';     Extra=@('-ExecCmds="BugItGo -45043 15304 350 12 -138 0, Input.+key Space, FOV 92, ShowHUD 0, DisableAllScreenMessages"');     Verify='BugItGo to:' }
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
