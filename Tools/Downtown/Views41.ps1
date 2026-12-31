param([string]$Name='Drive41',[int]$ResX=2560,[int]$ResY=1440,[int]$OnlyView=0)
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$game="$root/Builds/$Name/Windows/Granville"
$prev="$root/Tools/Downtown/Previews"
New-Item -ItemType Directory -Force $prev | Out-Null

# 4 matched 1440p Phase 1 verification captures (reproducing exact playtest timestamps):
# 1: Lions Gate Bridge south-to-crest deck check (01:44.0 / 01:45.4 — zero legacy deck strips!)
# 2: Burrard Street Bridge deck & parapet (01:40 — clean roadway & skyline)
# 3: Pacific Blvd Waterfront & Seawall Railing (00:55)
# 4: Mainland St Rainy Night control baseline (00:00 — verify reflections & contrast preserved)
$views=@(
    @{ Id=1; Tag='LionsGate_CleanDeck'; Extra=@('-ExecCmds="BugItGo -116360 -455590 6620 0 -80 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=2; Tag='Burrard_DeckCheck';   Extra=@('-ExecCmds="BugItGo -122040 -3170 2640 0 112 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=3; Tag='Pacific_Seawall';     Extra=@('-ExecCmds="BugItGo 43500 -4200 -240 0 -135 0, Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='BugItGo to:' }
    @{ Id=4; Tag='Mainland_Control';    Extra=@('-ExecCmds="Input.+key Space, FOV 90, ShowHUD 0, DisableAllScreenMessages"'); Verify='YaletownVehicleRigComponent:' }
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
